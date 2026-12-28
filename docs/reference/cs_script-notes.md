# cs_script notes (what the port scripts rely on)

CS2 has no VScript. Map logic that CS:GO did with VScript, `AddOutput` tricks, or entities CS2 dropped is rebuilt in **cs_script**
(JavaScript, `import { Instance, ... } from "cs_script/point_script"`). These are the patterns every port script in `ports/*/scripts/` uses.
For the full API see Valve's [Scripting API page](https://developer.valvesoftware.com/wiki/Counter-Strike_2_Workshop_Tools/Scripting_API).

## Spare ammo is counted in magazines

`GetReserveAmmo` and `SetReserveAmmo` count **magazines, not rounds**, for every gun whose `weapons.vdata` has `m_bReserveAmmoAsClips = true`: all but the Nova, XM1014 and Sawed-Off, which count shells. **Seen in game**
(27 Dec 2026, cs16_dust2): a Glock written with 40 had 3, the most CS2 lets it have, and read back 3; a script that takes that for three rounds sells ammo without end.

- `SetReserveAmmo` cuts to `m_nPrimaryReserveAmmoMax` (2 to 4 magazines, 32 shells).
- The API has no flag for it. `GetData().GetMaxReserveAmmo()` should tell: 2 to 4 is less than the magazine (`GetMaxClipAmmo()`), 32 shells are more. That it returns the vdata's number is an assumption, so the script also learns
  from what it reads back after writing. `projects/cs21.6/src/cs2/40_buy.js` (`getSpare`, `setSpare`, `maxSpare`) converts in one place; everything else speaks rounds.
- **An entity's class is not the weapon's name:** the M4A1-S is an entity of class `weapon_m4a1` (seen in game: `ent_fire` finds it only by that). `GetData().GetName()` tells them apart. By the same rule the USP-S should be
  `weapon_hkp2000`, the MP5-SD `weapon_mp7`, the CZ75 `weapon_p250` and the R8 `weapon_deagle` (not looked at). Whether `FindWeapon(name)` goes by class or by name is not known.

## Wiring a script into a map

- Source: `content\csgo_addons\<addon>\maps\scripts\<name>.js` (or `scripts\<name>.js` in the older jail ports). It compiles to `.vjs_c`.
- A `point_script` entity with `cs_script` = `maps/scripts/<name>.vjs` (note `.vjs`, not `.js`) and a targetname, e.g. `<addon>_io_script`.
- Map I/O talks to it with `RunScriptInput` and the input name as the parameter:
  `trigger OnStartTouch → <addon>_io_script RunScriptInput Speed_3`. The script listens with `Instance.OnScriptInput("Speed_3", ({ activator, caller }) => ...)`.
  The activator is passed through, so `!activator` logic works.
- Because inputs are plain strings, one script can expose a family of inputs from a data table. The pipeline generates `Cmd_<n>`, `Score_<n>`,
  `Speed_<x>`, `Gravity_<scale>` and `PushIn_<n>`/`PushOut_<n>` from the map (`gen_script.py`, `push_tail.js`, `gravity.py`). `SetDest_<tele>__<dest>`
  and `Equip_<equip>` exist only in hand-written ports (mg_mario_party's `mario_io.js`, mg_50arenas' `a50_io.js`).
- `RunScriptInput` carries only the input name, no value: encode numbers in the name and parse them in the script.
- Hammer's build log warns "Parameter 'x' corresponds to an entity target name, but is sent to input 'RunScriptInput'..." when an input
  name happens to match an entity name. That warning is harmless.
- The command-line build compiles `maps/scripts/*.js` with the other addon assets (`build_maps.ps1`).

## Activators: pawn or controller

Triggers pass the **player pawn**. Some outputs pass the controller. Every script normalises:

```js
function toPawn(ent) {
    if (ent instanceof CSPlayerPawn) return ent;
    if (ent instanceof CSPlayerController) return ent.GetPlayerPawn();
    return undefined;
}
```

Per-player state is keyed by `pawn.GetPlayerController().GetPlayerSlot()` and cleared in `Instance.OnPlayerReset` (respawn, team
change or round restart) and `OnPlayerDisconnect`.

## Ticking

`Instance.SetThink(fn)` + `Instance.SetNextThink(Instance.GetGameTime())` runs `fn` every tick. Only keep it running while something
needs it: the generated scripts share one think loop with a list of thinkers, and stop asking for the next tick when none are active.
A thinker that wakes the loop again from inside the think (a timer that schedules another) must not be lost: if the loop is
marked running, `wakeThink()` was a no-op and the think then stopped because no thinker reported active (mg_damons_headshot,
simulated: no teleport on some rounds). Set a `rewake` flag there and keep the loop going when it is set.

## Reading player input (game_ui is dead)

`pawn.IsInputPressed(CSInputs.FORWARD | BACK | LEFT | RIGHT | JUMP | DUCK | USE | WALK | ATTACK | ATTACK2 ...)`.
The vehicle scripts **poll every tick and diff against their own state** instead of relying on `WasInputJustPressed`. A poll can be a
tick late, but it can't miss a release. A missed release would leave a thruster running forever.
`pawn.GetEyeAngles()` gives the view direction (yaw for "forward").

## Moving things

- Players: `pawn.Teleport({ position, angles, velocity })` and `pawn.Move({ velocity })` / `pawn.Move({ position })`. `Move` keeps
  interpolation. Some scripts keep `Teleport` as a fallback flag in case `Move` looks rubber-bandy.
- Writing angles to a player also turns their body. For a vehicle camera, set only the position and let the pilot aim with the mouse (helicopter).
- `pawn.SetEyeAngles(angles)` after a teleport, to face the destination like `trigger_teleport` does.
- **Several players teleported in one tick:** do not look for a free spawn point by reading the others' `GetAbsOrigin()`. mg_trenchwarfare put two or three men on the
  same point that way; with `mp_solid_teammates 1` they stayed stuck inside each other (seen in game 23 Dec 2026; `developer 1` prints "server stuck on object"). The likely
  reason is that a teleported pawn still reports its old place in that tick. Remember each target yourself for about half a second and give the next man a spot beside it:
  `TraceBox` (32x32x72, `ignorePlayers`) for the way there and the floor, then `TracePlayer({ start, player, isDucked: false })` without `end`, which only tests whether the place is valid
  for that player. `TraceBox` alone is not enough: it does not see player clips (computed for that map: the fourth man at a post stood in the clip stairs of a fire step).
- Physics props: setting velocity on a physics box loses to floor friction. For a box that has to slide (Mario Party's chain chomp),
  freeze its motion and move it with the script each tick. Script-flown projectiles (bullet bills) also stay motion-disabled and are
  moved each tick, with `Instance.TraceLine({ start, end, ignoreEntity, ignorePlayers })` to stop them at walls.
- Ground movement speed (player_speedmod replacement): set the horizontal velocity from the keys every tick while on the ground
  (`pawn.GetGroundEntity()`). Scale by the **held weapon's** run speed (`pawn.GetActiveWeapon().GetClassName()` → table), because CS:GO's
  speedmod scaled the weapon's max speed. Pre-multiply by `1 / (1 - 5.2/64)`, because the player's own movement applies `sv_friction 5.2`
  to the velocity you set before it moves.
- Gravity (trigger_gravity replacement): while airborne, add back `(1 - scale) * 800 * dt` of vertical velocity each tick.
- **Slow falls (parachute, fast rope) and water.** The API has no water query and no gravity for a single player (searched in `point_script.d.ts`, 24 Dec 2026). A slow fall is one
  velocity set every tick while `pawn.GetGroundEntity()` is empty; for water, let the generator export the height of the map's own water. mg_monsoon's parachute (Simulated, not seen
  in CS2) was tested for: death under the canopy, disconnect, side change, round end, water, a roof, hung up on a ledge, leaving the play area, two at once, more jumpers than
  canopies. Expect a slight tremble in the player's own view, as with every velocity the server sets.
- **Clip brushes and script-moved things** (IRONFRAME, 10 Nov 2026 playtest: mechs walked through skink52's `toolsclip` boxes over props whose
  collision he had removed). `Instance.TraceLine` / `TraceSphere` / `TraceBox` take no collision mask and pass through player clips; only
  `Instance.TracePlayer({ start, end, player, isDucked })` traces "as a player would collide" (the pawn's hull, standing 32 x 32 x 72 with
  `isDucked: false`, feet at the origin; the result has `startedInSolid`). The pawn only sets the hull and what it ignores, so a script that moves
  pawn-less things (AI mechs, vehicles) can pass any live pawn, e.g. one parked in a booth. Treat a hit on another `CSPlayerPawn` as no hit (hidden rider
  pawns), skip the check when no pawn exists, and stop calling it after it throws. A thing bigger than the hull: sweep the hull at a few heights above
  the step height, a body radius ahead of the move, and treat the hit as a plane (push the new position back to the radius in front of it: that stops
  and slides in one step); trace the hull down for clip tops to stand on. Budget: clips are not where line traces find anything, so IRONFRAME learns them
  (a hull sweep along each mech's next 8 ticks of travel, once every 8 ticks; a hit a line trace doesn't share marks the cells) and runs the full check
  only in marked cells: about one hull trace per mech per 8 ticks in the open, and a per-tick budget (64) above which slow mechs sweep every other
  tick (worst case, every cell marked: 117 -> 64 hull traces a tick at 64 mechs on the mock engine) (`src/core/20_mech.js IF_clipStep`,
  `src/cs2/90_main.js world.traceClip`).
  **Unverified in game** (written from point_script.d.ts; the mock engine has TracePlayer as a plain trace).
- **The sky is solid to traces.** A trace that reaches the skybox (toolsskybox shell) hits it, so script projectiles flying up "explode on the sky".
  Measure the sky height at load (`TraceLine` straight up from just under the play ceiling at a few points), keep flying things under it, and make one
  that reaches it vanish without an impact (IRONFRAME `IF_capZ` / `IF_atSky`; Dunes: sky 6 143 against a 5 000 play ceiling).

## Weapons

- `pawn.GiveNamedItem("weapon_x")`. CS2 gives a duplicate if the player already has one, so check first:
  `pawn.FindWeapon("weapon_x")`, or `pawn.FindWeaponBySlot(CSGearSlot.KNIFE)` for knives (knife class names vary).
- `pawn.DestroyWeapons()` strips everything (spawn strip, `player_weaponstrip`).
- A weapon's targetname does **not** survive being picked up. To track a specific map weapon, watch the named entity while it's on the ground
  and record who takes it (`buff_new.js`).
- `pawn.GetActiveWeapon()?.GetData()` gives the CS weapon data (name, type, gear slot, price, damage...).
- `GiveNamedItem` doesn't fire the weapon's `OnPlayerPickup`, so a map output on pickup won't see script-given weapons.
- `GiveNamedItem("weapon_knife")` / `"weapon_knife_t"` gives the player's inventory (loadout) knife, not the default one
  (skink52, cs16, 6 Dec 2026), so a script can't force the default knife back that way. cs16 gives `weapon_knife_css` (the Classic
  Knife) instead, with its vdata model swapped; whether CS2 gives that class as itself is not yet seen in game.
- Spawn loadouts from `OnPlayerReset` alone can miss the map's first round: players who spawn while the map loads may do so before the
  point_script is active, so no `OnPlayerReset` reaches the script for them (skink52: mg_balistic_course players often had no knife,
  "especially in the first round", 14 Dec 2026; cause inferred, not yet seen in game). `tools/coursefinish.js` also sweeps every live player
  0.5 / 2 / 5 s after round start and script start, giving the knife only to those without one. The pipeline's `SPAWN_EQUIP_JS`
  (`gen_script.py`) sweeps the same way, equipping only live players it hasn't equipped since the round (or script) started, so
  weapons picked up after spawning are left alone.
- There's no setter for a player's speed multiplier. Ground speed is set through velocity (above); servers running CounterStrikeSharp can
  use a plugin that sets `VelocityModifier` instead.

## Entities and I/O from script

**API moves (CS2 updates 22 Oct and 5 Nov 2026).** The `Instance.*` names below still work but are marked deprecated ("will be removed in a
future update"). New code uses the new homes.

**Where this repo stands (11 Nov 2026).** Every `ports/*/scripts/*.js` and every stage C script generator in `tools/` was moved to the new
calls by `tools/jsapi.py` (317 calls in 36 port scripts, 17 template lines in six generators), one call at a time by the rules in the table;
mg_fred_all's damage gate was moved by hand from `OnBeforePlayerDamage` to `OnModifyPlayerDamage`. Checked: `api.py --strict` (no invalid, no
deprecated call), `tscheck.sh` (no new type error; one old one gone), and the stand-in engine, whose fired inputs, commands and errors were
the same before and after for all 55 scripts. That is **simulated**. Not checked in CS2: nothing was compiled or loaded for this change, and
the copies of these scripts in the addon folders on the PC were not touched (they keep the old, still working calls until the next port run
or a deliberate copy). What the typings cannot tell us, and so is assumed until seen in game: `Entities.FindByName(n)[0]` is the entity the old
`FindEntityByName(n)` returned when several share a name; `Console.Log` prints where `Instance.Msg` printed (the live-test probe in
`autoport/livetest.py` parses that output, so it stays on `Instance.Msg` until checked in game); `ent.FireInput` on an entity variable that is
`undefined` throws a TypeError in the script where `EntFireAtTarget({ target: undefined })` was the engine's to reject.
**First in-game check (11 Nov 2026, CS2 build 10955, mg_minecraft_multigames re-ported with the new generators, one player, tools mode).**
The script loaded with `import { Instance, Console, Entities, GameRules, ... }` and no script error in the console, and its
`Console.ServerCommand` calls ran: the map's `say @[Map] ...` lines appeared in chat and its `sm_cvar` lines reached the command filter
(`WORKSHOP COMMAND: sm_cvar does not exist, ignoring`). So the three new globals import, and `Console.ServerCommand` is **in-game verified**.
The log stops before a round ended, so `Entities.FireInput` and `GameRules.SetRoundRemainingTime` (the round-end section) were not seen to run;
`Console.Log`, `Entities.FindByName`, `ent.FireInput` and `Entities.ConnectOutput` are not used by this map. Those stay simulated.
Deprecated calls kept on purpose are listed with reasons in `create/test/api_allow.txt` (the probe; the original addons under `projects/`,
whose own stand-in engines do not all model the new globals yet). CI fails on a deprecated call that is not in that file.

| Old (deprecated) | New |
|---|---|
| `Instance.FindEntitiesByName(n)` / `FindEntitiesByClass(c)` | `Entities.FindByName(n)` / `Entities.FindByClass(c)` (both return arrays) |
| `Instance.FindEntityByName(n)` / `FindEntityByClass(c)` | no single-entity replacement: `Entities.FindByName(n)[0]` |
| `Instance.EntFireAtName({ name, input, ... })` | `Entities.FireInput({ name, input, ... })` |
| `Instance.EntFireAtTarget({ target, input, ... })` | `target.FireInput({ input, ... })` |
| `Instance.ConnectOutput(ent, "OnX", cb)` / `DisconnectOutput(id)` | `Entities.ConnectOutput({ target: ent, output: "OnX", callback: cb })` / `Entities.DisconnectOutput(id)` |
| `Instance.Msg`, `ServerCommand`, `ClientCommand`, `RegisterCheatCommand` | `Console.Log`, `Console.ServerCommand`, ... (plus `Console.GetConvar*`, `SetConvar`) |
| `Instance.IsWarmupPeriod`, `IsFreezePeriod`, `GetRoundsPlayed`, `Get/SetRoundRemainingTime`, `AddTeamMoney` | same names on `GameRules` (plus `TerminateRound`, `Start/EndWarmup`, `Get/AddTeamScore`) |
| `Instance.OnBeforePlayerDamage(cb)` | `Instance.OnModifyPlayerDamage(cb)`: a different event (typed, after hitgroup multipliers, not called for zero damage); move by hand |
| `Instance.EntFireAtName(name, input, data, delay)` (positional) | `Entities.FireInput({ name, input, value, delay })`; by hand: the third argument was a value or an object |

Import the new tops alongside `Instance`: `import { Instance, Entities, Console, GameRules } from "cs_script/point_script"`.
Also new on 5 Nov: `Entities.Spawn([{ classname, origin, angles, ...keyvalues }])` (experimental: spawn entities without a point_template; only `prop_*`, `func_*`, `light_*`, `trigger_*`, `weapon_*`, `snd_*`, `cable_*`, `info_target*` and a few more, never a `custom_hud_layout`: [gotchas](cs2-gotchas.md#hud-radar-loading-screens-and-workshop)),
`Instance.Precache({ entities: [...] })`, `Instance.OnBotControl`, `CSPlayerController.IsControllingBot` / `GetControlledBotPawn`, `CSPlayerPawn.Reset`.
Behaviour changes on 5 Nov: calling a method on a removed entity now logs `Method X.Y invoked on an invalid entity.` (check `IsValid()` first on
anything held across a round restart), and `ConnectOutput` logs `Couldn't find output named ...` for a misspelt output. `Instance.GetTraceHit`
(long deprecated) is gone from the typings. A type-check of all 54 port and project scripts against the 5 Nov `point_script.d.ts` found no new errors.

- `Instance.FindEntityByName`, `FindEntitiesByName`, `FindEntitiesByClass`.
- `Instance.EntFireAtName({ name, input, value, activator, delay })` / `EntFireAtTarget({ target, input, ... })`. For example `KillHierarchy` on a
  projectile also kills the trigger_hurt parented to it.
- `Instance.ConnectOutput(entity, "OnTrigger", cb)` to listen to an entity's output. The returned id goes to `DisconnectOutput` (Mario Party re-hooks its math_counters every round, because map entities respawn each round).
- `entity.SetEntityName(name)` replaces `!activator AddOutput "targetname x"` (filter_activator_name tricks).
- `entity.SetColor({ r, g, b, a })` replaces `Color` / `Alpha` / `rendermode` AddOutputs on players and props.

## Rounds, damage, score

- **Read a yes/no convar with `Console.GetConvarBoolean`.** `Console.GetConvarNumber("mp_respawn_on_death_t")` returns undefined and prints "invoked with name of incompatible convar" with a stack.
  A script that puts such a setting back when a mode config changes it is blind that way (mg_trenchwarfare, seen in CS2 on 27 Dec 2026; after the change the test server printed "was 0: set to 1").
- `Instance.OnRoundStart`, `OnRoundEnd`, `OnBeginRoundRestart` (reset per-round state). In CS2 map entities respawn each round, as in CS:GO,
  so anything hooked with `ConnectOutput` has to be hooked again in `OnRoundStart` (ba_jail_skylight's keypad, Mario Party's counters).
- `tscheck.sh` passes a script that declares the same function twice (mg_kohztec_course, 30 Nov 2026); it fails to load. The mock engine catches it, so run
  the mock after every generated edit.
- Cancel or change a hit with `Instance.OnModifyPlayerDamage(ev => ({ abort: true }) | ({ damage: n }) | ({ damageFlags }))`. It runs after hitgroup
  multipliers and doesn't fire for zero-damage hits. The older `OnBeforePlayerDamage` is marked deprecated in Valve's `point_script.d.ts`
  (no port script uses it since 11 Nov 2026; mg_fred_all's gate was the last), as are `OnBeforeReload`/`OnReload`
  (use `OnScriptReload`). New scripts use `OnModifyPlayerDamage`.
- Map-specific gates (e.g. mg_fred_all's `EnableDamage`): a trigger fires `RunScriptInput <name>` on `<addon>_io_script`, the script sets a flag,
  the damage hook aborts hits while it's off, and `OnRoundStart` resets it.
- `controller.AddScore(n)` replaces `game_score`. It adds to the scoreboard's score column, not kills.
- `Instance.ServerCommand("...")` replaces `point_servercommand`. Chat lines sent this way show as "Console: …". Servers can block `say`
  from maps, in which case the chat line just doesn't appear.
- `math_counter` values reach outputs as floats ("5.000000"). Round them in script before comparing or passing to a `logic_case`.

## HUD overlays (env_screenoverlay replacement)

A `custom_hud_layout` entity points at `panorama/layout/custom_game/<x>.xml` (+ `styles/custom_game/<x>.css`). The script shows and hides
panels by id (`Show_<overlay>` / `Hide_<overlay>`). See `ports/mg_mario_party/panorama/` and `scripts/overlays.js`.

## Debugging

`Instance.Msg("...")` writes to the console. `Instance.DebugScreenText`, `DebugLine`, `DebugBox` and `DebugSphere` draw in game. `OnScriptReload`
keeps state through a hot reload when the `.js` is recompiled while the map is running.

# Patterns from the original addons

The sections below come from the games written entirely in cs_script (Hellmatch, Space Racer, mg_trenchwarfare, Puppet Brawl, mg_deku_tree).
They apply just as well to port scripts. Methods are from Valve's `point_script.d.ts`, which is kept in `create/test/` for type-checking.

## Kills, rounds and score

- **A real kill from script** (killfeed, scoreboard, rank plugins):
  `victim.TakeDamage({ damage: 1000, attacker, inflictor: attacker, damageTypes: CSDamageTypes.BULLET, damageFlags: CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR })`.
  Let it through your own `OnModifyPlayerDamage` gate. If the attacker's pawn is dead, pass its controller. `attacker` undefined = world kill (no −1).
- Scripted kills need `mp_respawn_immunitytime 0` (immunity blocks them), `mp_teammates_are_enemies 1` (otherwise same-side kills are teamkills, −1),
  and respawn cvars (`mp_respawn_on_death_t/ct 1`) if players should come back. Skip kills during warmup.
- Don't kill with `Kill()` or a `trigger_hurt` when credit matters (no attacker). For thrown/physics kills remember the last hitter (dodgeball: `OnDamaged` activator).
- Queue kill-share kills one every few ticks so the killfeed rolls; drop or give to world any queued kill whose victim's or killer's slot changed hands
  (that bug once turned real kills off for a whole map).
- Assists: mg_trenchwarfare's design assumes CS2 counts an assist only when the assisting player dealt a sizeable non-lethal share first
  (it gives ≥55 damage). **Unverified**: a design choice in that project's notes, not confirmed in game.
- **Hiding the killer** (cs2mapTTT, mock-tested only): in `OnModifyPlayerDamage`, when a player hit would be lethal (`damage >= victim.GetHealth()`), return
  the damage with `damageFlags | PREVENT_DEATH`; in `OnPlayerDamage`, if the victim is left on ≤1 hp, queue a world kill for the next tick
  (`TakeDamage({ damage: 1000, damageFlags: FORCE_DEATH | IGNORE_ARMOR })`, no attacker, behind a re-entry flag). The killfeed shows only the death;
  keep the real attacker from `OnPlayerDamage` for your own scoring (`AddScore`). Armor can still save the victim (health > 1), which is correct.
- Hidden kill credit leaks through the scoreboard if you `AddScore` the real killer during the round: hold score changes per player and apply them in
  `OnRoundEnd` (cs2mapTTT). Whether CS2 still gives an assist to an earlier hitter on a world kill is untested.
- **SetHUDVisibility also blocks weapon switching** (cs2mapTTT, in game 29 Oct 2026): players couldn't change from the pistol to other weapons while
  CS2's HUD was hidden (the weapon selection is part of the HUD). Only use it where the script controls weapons itself.
  It hides the chat box too: `messagemode` does nothing (cs2mapTTT, in game). cs2mapTTT mirrors `OnPlayerChat` lines on its HUD and lets a key
  (Ctrl+F) show CS2's HUD for a few seconds to type.
  Workaround (cs2mapTTT): switch weapons from script on a key the script can read: tap F (`LOOK_AT_WEAPON`) → `pawn.SwitchToWeapon(next)` over
  `FindWeaponBySlot(RIFLE/PISTOL/KNIFE)` + `FindWeapon(<grenade/taser/healthshot>)`.
- **Move a `prop_ragdoll` with `Move({velocity})`, never `Teleport({velocity})`** (measured in CS2, 28 Dec 2026): the second one shoots it out of the map; see the gotchas, "carries a `prop_ragdoll`".
- **Don't `SetModel` a spawned `prop_ragdoll`, and don't `Teleport` it** (cs2mapTTT, server crash 29 Oct 2026, read from the minidump): the crash was a
  null read inside the ragdoll's Teleport (server.dll, a loop over its bone list), called from the script's `Teleport` right after `SetModel`.
  Spawn ragdolls with the right model in the template and leave them to physics.
- **Hiding CS2's own HUD:** `Instance.EntFireAtTarget({ target: pawn, input: "SetHUDVisibility", value: false })` (`true` brings it back). All or nothing,
  **the chat included** (Skylark, 15 Dec 2026: players can't read or type chat, so `!` commands go blind; Skylark now leaves CS2's HUD on
  and covers its team bar and health box with opaque panorama plates instead);
  the map's custom HUD stays. Used in game by the Dogfight addon (`flightNativeHud`, default on after a player test: "way better"); it re-sends it on every
  spawn because a spawn can give the HUD back. It's a server-side pawn input, not a client cvar, so it shouldn't need `sv_cheats` (assumed; Dogfight's
  tests were standalone). Dogfight skips it when a server plugin owns the HUD bits. Confirmed in CS2's server.dll (29 Oct 2026 build) as a
  `CBasePlayerPawn` input next to `SetFogController` and `SetHealth`; the pawn's networked `m_iHideHUD` is what it sets. cs2mapTTT uses it to drop the killfeed and draws its own health/ammo/crosshair.
- Without that input, an opaque custom HUD panel over the feed area hides the killfeed: the kill feed and the Tab scoreboard draw under a
  `custom_hud_layout` (cs2mapTTT, in-game verified 30 Oct 2026; [hud.md](../creation/hud.md)). The client cvar `cl_drawhud_force_deathnotices -1`
  via `ClientCommand` is unreliable and may persist on the player's client.
- Respawn only in some phases (prep/warmup): flip `mp_respawn_on_death_t/ct` from script per phase (cs2mapTTT).
- Round winner without an `info_map_parameters`: `mp_default_team_winner_no_objective 2|3`, `mp_ignore_round_win_conditions 0`, `SetRoundRemainingTime(1)` (cs2mapTTT fallback, unverified).
- A slot can change hands with no disconnect event: compare the controller object per slot each tick and reset per-player state when it changes (cs2mapTTT).
- **`OnPlayerConnect` can come without a `player`**, although the typings promise one: for a bot CS2 fires it before the controller exists (seen in CS2, 27 Dec 2026: 14 bots of 14, the exception stood one line above
  `ClientPutInServer create new player controller [name]`). For people nobody has looked yet: check there too. Don't build on this event: start a player's state at the first moment with a controller, whichever comes
  first (`OnPlayerActivate`, `OnPlayerReset`, the next think), in one function all of them call, and let it throw away what the slot's last holder left (`claim` / `forget` in cs2mapTTT's `ttt.js`). The mock does the same to bots; `barejoin` does it to everybody.
- After `TakeDamage`, check `victim.IsAlive()`; if the victim survived, log once that a scripted kill was blocked (plugin or damage settings)
  (Space Racer). Space Racer kills with `CSDamageTypes.VEHICLE` (killfeed icon unverified).
- `Instance.OnPlayerKill` also fires for deaths the script didn't cause (admin slay, world): update the game's own state there too (Hellmatch).
- **A killed pawn and the custom camera** (IRONFRAME, Nov 2026; mock-tested, unverified in CS2): while the pawn is dead the client shows CS2's
  observer / death view, so a script camera (garage, spectating, death orbit) needs a live pawn. Revive it with `pawn.Reset()` (alive, default
  loadout; hide and park it again) about 1.5 s after the scripted kill, when a menu opens, or when the player spectates. A server's
  `mp_respawnwavetime_t/ct` (common: 10 s) otherwise keeps pawns dead past an 8 s respawn watchdog, which then switches real kills off for the
  whole map: send `mp_respawnwavetime_t 0` / `_ct 0` with the respawn cvars.
- Respawn watchdog: after a scripted kill in a respawn mode, wait for `OnPlayerReset`; if CS2 hasn't respawned a still-present player within 8 s,
  count a failure, and after several in a row (Hellmatch 3, Space Racer 2) stop using real kills and log "check mp_respawn_on_death_t/ct".
  Switching off after one failure was tripped by bot kicks. One-life modes can batch the CS2 kills until the round ends and apply them in order.
- **End a round with a winner:** `EntFireAtName({ name: "<info_map_parameters name>", input: "FireWinCondition", value: CSRoundEndReason.TERRORISTS_WIN })`
  (or `CTS_WIN`, `DRAW`). Fallback: `Instance.SetRoundRemainingTime(1)`. Keep `mp_ignore_round_win_conditions 1` while the script runs the round and set it to `0` just before firing (Hellmatch, verified). Run the CS2 round clock ~15 s
  longer than the game's own clock.
- Round fallback: if CS2 hasn't ended the round ~20 s after the game finished (warmup, or a plugin blocked `FireWinCondition`), start the next
  game round from the script (Space Racer `ROUND_END_WAIT`). `OnRoundEnd(({ winningTeam, reason }))` logs what CS2 decided.
- `Instance.SetRoundRemainingTime(s)` / `GetRoundRemainingTime()` set and read the round clock directly (no need for a huge `mp_roundtime`).
  Do not end a round on one low reading: in one tools session (trench warfare, 24 Dec 2026, map reloaded by `buildcubemaps`) rounds ended as if no time was left while the HUD showed 59:35 (the reading itself was not logged; cause unknown, not reproduced). Require that the clock was seen running down, else count yourself.
  `IsWarmupPeriod()`, `IsFreezePeriod()`, `IsTeamIntroPeriod()` tell you the phase.
- Money off: `mp_playercashawards 0`, `mp_teamcashawards 0`, `mp_startmoney 0`, `mp_maxmoney 0`, `mp_afterroundmoney 0`, plus
  `mp_buy_anywhere 0`, `mp_buytime 0`, `mp_death_drop_gun 0` (Hellmatch, Space Racer). `sv_disable_radar 1` if the radar would show parked pawns.
  Offer a switch (Hellmatch `APPLY_CVARS`) so a server can keep its own config. Auto teams without the menu:
  `mp_force_assign_teams 1`, `sv_disable_teamselect_menu 1`. No starting pistols: `mp_t_default_secondary ""`, `mp_ct_default_secondary ""`.
- Talking to a server plugin (full guide with a protocol and test plan: [map-server-hooks.md](../creation/map-server-hooks.md)): `Instance.ServerCommand("echo <plugin_cmd> {slot} …")` is the only channel. Send it through `echo`: a
  dedicated server drops any command a Workshop map sends that is not on Valve's allow list (`scripts/workshop_cvar_whitelist.txt` in
  pak01; the console prints `DISALLOWED WORKSHOP COMMANDS: <cmd>`) unless it runs with `-disable_workshop_command_filtering`, and
  `echo` is on the list. The plugin listens to `echo` and acts on lines that start with its command (SlimeMG: `mgstat`,
  `ttt_srv_msg`, `ttt_srv_hello`; 8 Nov 2026). Without a plugin the line only prints in the server console.
- The other way, plugin to script: the plugin sends the `point_script` `RunScriptInput <name>` and the script's `OnScriptInput(name)` runs. Scripts can't
  read cvars, and `RegisterCheatCommand` needs `sv_cheats`, so this is how a server switches a map script off (cs2mapTTT `ttt:server`; untested with a real plugin).
- Data from plugin to script rides in an entity's **targetname**, read with `GetEntityName()` (IRONFRAME: the plugin renames a map
  info_target with `AddOutput "targetname ..."` before the input; unverified). A variant that needs no map entity (mg_monsoon's
  MonsoonMode, 19 Dec 2026, also unverified in CS2): the plugin spawns an `info_target` with the payload as its targetname
  (`CEntityKeyValues` at `DispatchSpawn`, so no AddOutput parsing of `:` or spaces) and passes it as both the activator and the caller of
  `RunScriptInput`; the script reads `inputData.caller || inputData.activator` (`OnScriptInput` hands both, per the typings). Put a sequence
  number in the name (`mv_mail.<seq>.<payload>`): if an input arrives with neither, the script can look the next unread mailbox up
  (`Entities.FindByClass("info_target")`) and drop one it already read, instead of applying an old payload twice. Keep payload fields to `[a-z0-9.-]`. Contract and mock: `projects/monsoon-cs2/docs/SCRIPT.md` "Server plugin bridge".

## Players: parking, cameras and input
- **The GOTV client is a player controller with `IsBot()` false** (24 Nov 2026, IRONFRAME): `GetAllPlayerControllers()` returns it,
  so a script that treats every non-bot as a human puts GOTV on a team and runs it as a player. There is no `IsHLTV`: check the
  name against a fixed list (SourceTV, CSTV, GOTV, plus any server's own name such as the JB box's "Slime Demo Recorder"). **Don't
  read `tv_name`**: Workshop scripts may not, so `Console.GetConvarString('tv_name')` prints `DISALLOWED WORKSHOP CONVAR: tv_name` and
  throws with a stack trace on every call, even inside try/catch (seen in Workshop Tools, 24 Nov 2026). IRONFRAME's `isGotv` in
  src/cs2/20_players.js.

- **Pawn parking** (games where the player isn't the pawn): freeze the pawn with `pawn.SetMoveType(CSMoveType.NONE)` in a sealed booth, hide it,
  drive the view with a camera, read input from the pawn. Restore with `CSMoveType.WALK`. Abort all CS2 damage to parked pawns except your own kills.
  Hiding: `SetModelScale(0.02)` (Puppet Brawl, mg_trenchwarfare), or `DestroyWeapons()` then `SetColor({ r: 255, g: 255, b: 255, a: 0 })`, restored
  with `a: 255` (Hellmatch, Space Racer; "own body hidden" confirmed in game). Don't use the alpha method on a pawn that still holds weapons
  (see [cs2-gotchas](cs2-gotchas.md#scripts-players-rounds-and-plugins)).
- **Custom camera:** `const cam = pawn.GetCustomCamera(); cam.SetParent(undefined); cam.SetMode(CustomCameraMode.CONTROLLED)` and move it with `Teleport`/`Move`.
  `CONTROLLED_POSITION` keeps mouse look client-side (instant); `CONTROLLED` takes the angles from the entity; `FOLLOW_POSITION` takes
  `SetFollowConfig({ followEntity, cameraOffset, clipCameraOffset })` (chase cams). Restore with `SetMode(CustomCameraMode.DISABLED)` and the parent you
  stored with `cam.GetParent()` when taking it. Puppet Brawl also calls `pawn.SetEyeAngles(...)` on take and `Move`s the camera every tick; guard with
  `typeof pawn.GetCustomCamera === "function"`. Spectators and unassigned players have no pawn, so no custom camera (the HUD still shows).
- **Where a FOLLOW_POSITION camera is** (for a crosshair ray): followed point = `followEntity` origin + `followOffset`; camera = that + `cameraOffset`
  turned by the eye angles, x forward, y LEFT, z up. The up axis of that frame is right x forward (forward x right points down: IRONFRAME's first version
  put its aim ray 2 x up under the real camera and every shot landed low). With `clipCameraOffset` the camera is pulled in toward the followed point in
  front of walls: a line trace from the followed point to the camera reproduces it closely enough. To put shots under a third-person reticle, trace the
  camera ray (from where it passes the player's own body, so the body and anything behind a pulled-in camera don't count) and fire from the muzzle at
  that point; when it is barely in front of the muzzle, fire along the camera ray instead (IRONFRAME `IF_reticle`).
- **FOV:** CS2's FOV 90 is horizontal at 4:3, so on 16:9 the real horizontal FOV is `2·atan(tan(45°)·(16/9)/(4/3))` ≈ 106.3°; framing distance =
  half-width / tan(hfov/2) (Puppet Brawl, Space Racer previews).
- **Lag:** with `CONTROLLED_POSITION` mouse look is client-side, but movement and shots simulated by the script arrive one round trip late; a map
  script can't lag-compensate (Hellmatch).
- After a teleport, `SetEyeAngles`, then ignore client yaw that differs by more than 2° for ~0.35 s while the client accepts the new view (Hellmatch).
- **Input:** `pawn.IsInputPressed(CSInputs.X)`, `WasInputJustPressed`, `WasInputJustReleased`. Usable: FORWARD, BACK, LEFT, RIGHT, JUMP, DUCK, USE, ATTACK, ATTACK2,
  RELOAD, WALK, LOOK_AT_WEAPON (F). The number keys (weapon slots) can't be read. Read edges every tick: 20 Hz polling missed quick taps.
  Masked calls (`IsInputPressed(A | B)`) are undocumented and unconfirmed: the helicopter port assumed ALL, Space Racer assumes "any of", detects it at runtime and
  logs which (`40_players.js justPressed`). Safest: test one key per call.
- **Chat commands:** `Instance.OnPlayerChat(({ player, text }) => …)`. Use `!` commands, and name only `!` in tips, help and docs: on a server with CounterStrikeSharp `/` lines never reach the map (CSS hides them; skink52, 14 Dec 2026). The SlimeMG plugin can still pass them on as `RunScriptInput <prefix><word>[_<arg>]` (`MapChatCommands`; IRONFRAME has its own), so a script registers one `OnScriptInput` per command word and per word + argument (inputs carry no text; cs16 `CMD_INPUTS`). Scripts can't send private chat or hide the typed line
  (show private help on that player's HUD instead); script `say` speaks as the host and hits the chat flood limit, so space lines ~1 s apart.
  Strip `;` and `"` from anything sent with `ServerCommand("say …")`: player and track names go into a console command (Hellmatch, Space Racer).
- **A `!` word that is not yours gets no answer.** A handler that replied "unknown command" talked over the server's own plugins (reported from the game, mg_monsoon, 23 Dec 2026).
  End the handler silently, stay silent on shop words too while your shop is not running, and don't print `!help` on the screen. Look words up in a `Map` or in an object from
  `Object.create(null)`: in a plain `{}` the word `!constructor` finds JavaScript's own property and counts as a command. Simulated: the mock fails if any HUD text or chat line answers a strange word.
- `Instance.ClientCommand(slot, "cl_hud_playercount_showcount 1")` is sent by Hellmatch once per arriving human; whether CS2 accepts it from a server
  is **unverified** (client commands from script have been unreliable, see the gotchas).
- `Instance.RegisterCheatCommand(name, cb)` adds console commands that work with `sv_cheats 1` (test hooks: `pb_cpu_match`).

## Spawning and moving things

- `pointTemplate.ForceSpawn(origin, angles)` returns the spawned `Entity[]`. **Pool** props (hide with a null model and park them) instead of spawning and killing;
  cap spawns per tick (Hellmatch: 20) to avoid hitches. Spawned props have blank names: `SetEntityName('<prefix><n>')` each one if it has to be an input
  target (e.g. a `SetSourceEntity` sound source). Template keys that worked for pools: `spawnflags 2`, `asynchronous 0`,
  `spawnGroupType INSERT_INTO_POINT_TEMPLATE_SPAWN_GROUP`, `clientOnlyEntityBehavior CREATE_FOR_CURRENTLY_CONNECTED_CLIENTS_ONLY`; source `prop_dynamic`
  with the null model, `solid 0`, `fademindist -1` (Hellmatch, Space Racer).
- **Start values overwrite what the map draws.** A script that sets every gun to pitch 0 at map start and at each round lays barrels flat that the map shows raised, and then they point into
  the next wall (noticed in the game, mg_monsoon, 23 Dec 2026). Export the rest pose of each prop the script moves from the generator, and test the pose after the start **and** after a restart.
- **Prop animation**: CS2's `prop_dynamic` has no `SetAnimation` input (see [cs2-gotchas](cs2-gotchas.md#entities-that-changed-or-vanished)):
  `SetAnimationLooping` + `SetIdleAnimationLooping` with the sequence name, `SetPlaybackRate` for speed. A model with one-frame pose
  sequences is a cheap way to show a state on one prop without moving it: mg_monsoon's capture flag has 21 poses `flag_00..20` of a
  `flag` bone and the script plays the one for the capture progress (`projects/monsoon-cs2/tools/mv_flag_anim.py`; simulated and compiled,
  unverified in game).
- Prop skins: `EntFireAtTarget({ target: prop, input: "Skin", value: n })`; `n` is the material-group order in the vmdl (default group = 0, then each
  `MaterialGroup`). Used for team colours (Space Racer) and animated textures (Hellmatch steps one group per frame every 8 tics).
- Teleport a prop only when it jumped more than ~400 u (Space Racer `TELEPORT_DIST`) or on a real reset; otherwise `Move`; send nothing for unchanged poses.
- `Instance.TraceLine({ ignoreEntity })` accepts an `Entity[]` (`point_script.d.ts`): mg_trenchwarfare's planes died on spawn until the ground trace ignored every aircraft.
- Teleport targets: any point entity works (the script reads its origin); `info_teleport_destination` is handy because Hammer draws the player hull.
- `Move` every tick for anything that moves (the client interpolates); `Teleport` only for the first placement and real jumps.
- Parenting a pooled prop to a moving one: `child.SetParent(parent)` keeps the child's world offset from where the engine has the parent at that
  moment. Put the child with `Teleport` at parent transform x local offset worked out from `parent.GetAbsOrigin()` / `GetAbsAngles()` (the
  engine's numbers, not the position the script last asked for: the parent may be parked, pitched, or mid-drop), then `SetParent`. A prop given
  back to the pool after riding a parent has a stale script-side position: `Teleport` it at its next use. (IRONFRAME `30_render.js
  propParentLocal`, `test/weapon_mounts.cjs` against a fake engine that models parenting; unverified in game, Nov 2026.)
- `entity.Glow(color)` / `Unglow()` outline props (unverified in game).
- `point_worldtext` from script: `EntFireAtName({ name, input: "SetMessage", value })` (use " " for empty).
- Sounds: pre-placed `point_soundevent`s; `EntFireAtTarget({ target: snd, input: "SetSourceEntity", value: "<entity name>" })`, then `StartSound`/`StopSound`.
  Whether the listener is the parked pawn or the custom camera is unverified. Sounds at arbitrary points: a ring of pooled invisible anchor props
  teleported to the spot and used as the source (Hellmatch 24, Space Racer 16), with a cap on sounds per tick.
- **Bone-merged agent on a script-driven rig** (Puppet Brawl): a `point_template` holding an invisible `prop_dynamic` rig plus an agent `prop_dynamic` with parent = rig and
  Parent Attachment `!bonemerge` (both not solid). The template `!bonemerge` parenting is verified (agents animated in game once the rig kept its bones);
  the fallback (`FollowEntity` with the rig's name when `agent.GetParent() !== rig`) is untested. Scale with `SetModelScale` on the rig only.
  Clips: `EntFireAtTarget({ target: rig, input: "SetAnimationLooping" | "SetAnimationNotLooping", value: clipName })` only when the clip changes, and
  `SetPlaybackRate` (rounded, sent only on change; 0 during hitstop).

## HUD (custom_hud_layout)

- **Never switch the HUD off for good after a few throws** (mg_monsoon playtest 1, 12 Nov 2026). Its pass-1 script stopped all HUD calls for
  the whole map after any 20 throws, from any player; a client that is still loading is the likely source (the stand-in, made to throw for
  a loading client, lost the HUD for every player 2 s into the map, which matches what was seen: no capture bar, no help card, no controls).
  Send calls to a client only once it is ready (`OnPlayerActivate`, with a timed fallback: a listen-server host can miss the event), hold
  back only the player whose call threw for a short doubling wait, then `ResetForPlayer` and send his whole state again; back off the layout
  only when several players fail together. Unverified in CS2: whether a call for a loading client throws or is only lost.
- Anything a player must know (captures, the chat commands) should also reach chat (`say`, paced about 1 s a line): a HUD that is not up
  then costs polish, not the game.

- **1024 panel ids per layout, for good.** The layout entity remembers every panel id a script has named (class or dialog-variable calls) in a
  table of 1024; past it nothing new updates (`The maximum number of panel ids has been reached`). Text = one Label + dialog variable, not a
  panel per character. Count with the mock (`panelids=950`). Details: [cs2-gotchas](cs2-gotchas.md#hud-radar-loading-screens-and-workshop).

- Methods: `SetHasClass(panelId, cls, on)` for everyone, `SetHasClassForPlayer(slot, panelId, cls, on)`, `SetDialogVariableString[ForPlayer]`, `Reset()`, `ResetForPlayer(slot)`,
  `SetInputCaptureEnabled(slot, on)` with `Instance.OnCustomHudClicked(({ player, layout, buttonId }) => …)`.
- Cost: cache what each panel (and each text line) last showed and send only changes. Hellmatch caps class changes at 600 per server tick and resumes next
  tick where it stopped; Space Racer uses 900 and refreshes half the players on even ticks, half on odd. Hellmatch measured the HUD at 54% of script time
  before line caching (64 players: 6.2 → 2.9 ms/tick, mock engine).
- Layout rules and Panorama quirks: [../creation/hud.md](../creation/hud.md).

## Performance

- CS2 warns "point_script … thinking for" on slow ticks. Native calls cost the most: don't call `IsValid` on every prop every tick (check every 8th/16th tick, or catch
  the error on use), cache `GetGameTime()` once per tick, skip moving things that haven't moved.
- Declare every field an object will ever have in its constructor (V8 hidden classes).
- Keep the think loop alive: reschedule in `finally`, and wrap each arena/instance's tick in its own try/catch.
- What took a 64-player script from 991 to 459 engine calls a tick, and the two faults that made: [guide.md](../creation/guide.md#what-made-a-64-player-script-cheap) (Simulated).
- A budget or cap that refuses work must remember the refusal: Hellmatch retried every refused HUD character for 64 players 35 times a second, 57 % of its
  script time (30 Nov 2026). Keep the smallest thing that was refused and skip the line until there is room for that.
- When the simulation runs slower than the server tick, let the in-between ticks touch only what is being interpolated (Hellmatch: a revision counter on the
  simulation, a list of moving things from the last full pass).
- Log script time once a minute (`Date.now()` deltas). Space Racer: 64 players ≈ 0.14 ms and ~215 engine calls per tick (measured on the mock engine, not a CS2 server).
  Hellmatch: 64 players 2.1–2.5 ms/tick average, ~560 engine calls/tick, measured in its own mock, which runs the script in a `vm` context (see Testing:
  those figures are probably pessimistic).
- Guard optional API: `typeof Instance[name] === "function"` before hooking `On*` events, and disable the HUD after a few throws (the HUD API is marked
  experimental) (Puppet Brawl). Retry `init()` every few seconds until the map entities are found; re-arm it ~0.5 s after `OnRoundStart` and after
  `OnScriptReload` (`OnScriptReload({ before: () => { cleanup(); return null; }, after: () => init() })`).
- Puppet Brawl imports only the names it uses from `cs_script/point_script`, on the theory that a name the runtime doesn't export stops the script
  loading. **Unverified**: other working scripts import `CustomHudLayout` without trouble.

## Testing without CS2

- **Take entity inputs from the game's FGDs**, not a hand-written table: mg_monsoon's stand-in allowed `SetAnimation` on `prop_dynamic` and
  passed every run while the rotors never turned in game. `projects/monsoon-cs2/test/mock.mjs` now reads `game/core/*.fgd` and
  `game/csgo/*.fgd` (class bodies, `base(...)` followed), fails on an input the class lacks (CS2 itself only prints a console line), and
  checks that an animation input names a sequence of the entity's model (its vmdl's `AnimFile` names).
- A stand-in that drops HUD calls for a loading client hides a script that turns its HUD off after throws; give the stand-in an option to
  throw there (`hudthrow=1`) and test that every other player keeps his HUD.

- Type-check: `sh create/test/tscheck.sh <script.js>` (Valve's `point_script.d.ts`, needs `npm i -g typescript`).
- Smoke test: `node create/test/mock_point_script.mjs <script.js> [entities.json] players=16 seconds=300` runs the real script on a stand-in engine with
  joins, inputs, damage, kills, respawns, chat and a disconnect, and fails on any exception or call outside the API. `create/dump_entities.py <vmap> entities.json`
  gives it the map's named entities.
- Bigger games keep the rules in plain JS (`src/core/`, no engine calls) and the CS2 side separately (`src/cs2/`), so the game itself runs in Node for balance sims
  (see [../creation/guide.md](../creation/guide.md)). Run mocks as ES modules, not a `vm` context: Space Racer measured `vm` timings ~2.5× too slow.
  Hellmatch's published numbers come from a `vm`-context mock, so treat them as an upper bound. Profile hot spots with `node --cpu-prof`.
- Prove a performance change alters nothing: run the mock with a fixed seed and a trace of every engine call (positions, models, HUD classes, sounds) before
  and after, and diff the traces (Hellmatch, Space Racer). The create mock's trace/perf/churn/HUD checks: [`create/test/`](../../create/test/).

## Physics and odd entities (from the ports)

- **Carrying / tethering by velocity spring** (seen in workshop map jb_watermelon_v2, id 3480208667, its medibeam gun drags a live player; cs2mapTTT uses
  the same idea for props and bodies): each tick, `ent.Teleport({ velocity })` toward the hold point with speed = gain × distance (cap it), angular velocity 0.
  Velocity-only Teleports don't hit the "teleported props aren't drawn" problem. Drop when too far, or when the holder stands on the object.
- Two scripts, one prop: mark a carried prop with `SetOwner(pawn)` so other scripts can skip it (`ent.GetOwner() instanceof CSPlayerPawn`); the generated io
  script's physics push does (`tools/physpush.py`, cs2mapTTT carry).
- Debris physics objects (func_physbox with the Debris flag, e.g. ttt_minecraft's gold block): the aim trace may miss them and triggers may not see them when
  moved by script. cs2mapTTT picks the carryable nearest the aim line and polls the object against the trigger's box (untested in game which of these is needed).
- Seen in that map's scripts but not in our `point_script.d.ts` copy: `Instance.OnGameEvent("round_start", cb)`, player inputs `AddAttribute`/`RemoveAttribute`
  (attribute filters), weapon inputs `SetAmmoAmount`/`SetReserveAmmoAmount`. Check Valve's current `point_script.d.ts` before relying on them.
- **Server-side bodies** (cs2mapTTT, untested in game): a `point_template` of a `prop_ragdoll` (stock agent model); on death `ForceSpawn` at the pawn, `SetModel` to the
  victim's `GetModelName()`, copy the velocity. Death is routed through the `PREVENT_DEATH` → queued kill path so the pawn can be shrunk (`SetModelScale(0.02)`,
  restored on `OnPlayerReset`) before dying, to hide the client ragdoll.
- **Killfeed off on CounterStrikeSharp servers:** a `HookMode.Pre` `EventPlayerDeath` handler with `info.DontBroadcast = true` (CSSharp docs example).
  Clients get no death event; the server and rank plugins still do; the scoreboard reads networked stats (expected to keep updating, unverified).

- Physics props that must slide or chase (Mario Party's chain chomp): `DisableMotion`, then `Move` them every tick with `TraceBox` per axis to slide along walls.
  `phys_thruster` and setting velocity both lost to floor friction.
- Ball games: hits from `OnBulletImpact({ weapon, position, hitEntity })` and `OnKnifeAttack`, low gravity by measuring and cancelling the engine's gravity
  on the ball (see the gotchas). Frozen-spawn physics balls need a nudge from script.
- Grenades: CS2 triggers don't see them; track from `OnGrenadeThrow({ projectile })` and test segment-vs-box each tick.
- `game_ui` replacement for vehicles: test each key separately (combined masks are unconfirmed, see Input above), drive thrusters with Activate/Deactivate,
  limit turn rate by measuring yaw change (there is no angular-velocity read).
- Script flight (mg_trenchwarfare): Source pitch + is nose down; steer yaw and pitch separately (a slerp flipped through the vertical); the ground trace
  ignores all aircraft; touching the ground is a crash.
- AFK: activity = any input or a view change > ~2°; warn at 20 s, move to spectate at 30 s, only count idling while actually playing. Position-based AFK plugins
  flag parked pawns.

## Vehicle flight that feels good (from the Dogfight jet mode, used in mg_trenchwarfare tw33)

- Mouse aim: read the eye every tick, raw; turn the nose toward it with a slerp, proportional and capped: `step = min(turnRate(v)·dt, GAIN·angle·dt)`
  (GAIN 4–5). One slerp gives a straight nose path with no overshoot or stepping. Bank comes from the yaw rate (rate-limited),
  A/D add a free roll on top that never changes the nose.
- Turn law: `rate·(refSpeed/max(v, minSpeed))^0.6`, clamped; times a stall factor for slow aircraft.
- Send angles continuous with the last ones (`anglesNear`: unwrap pitch/yaw/roll, or the equivalent (180−p, y+180, r+180) triple), or a
  yaw of 180 flickers between +180 and −180.
- Never sum or slerp two nearly opposite directions for an aim (bounds "turn home" blend, a reversal): the result's great circle tips over the
  top and the aircraft climbs vertically. Blend heading and climb separately, and cap the aim to 90° off the heading for a level turn.
- Guns that converge on the crosshair: rebuild the FOLLOW_POSITION camera position (followed point + cameraOffset turned by the eye angles),
  trace along the eye, aim the rounds at the hit point within a few degrees of the nose.
- `SetNextThink` first in the think and try/catch per player: one exception otherwise stops the script until the next round.

- Removing an entity (`Remove()` or a `Kill` input) also removes everything still parented to it. To keep the children, unparent them first
  with `ent.SetParent(undefined)` (synchronous; an EntFire `ClearParent` is queued and runs too late) and remove the parent afterwards
  (mg_yolo_multigames creeper: removing the knife took the whole creeper with it, 29 Oct 2026; inferred from the in-game result).
- **Replacing the Tab scoreboard** (cs2mapTTT): a `custom_hud_layout` is drawn over CS2's scoreboard, so an opaque panel shown by `.HUD_SCOREBOARD_VISIBLE .Board.stOn { opacity: 1; }` covers it with no script lag; the script fills its rows (dialog variables, row classes) about once a second and on `IsInputPressed(CSInputs.SHOW_SCORES)`. The same trick covers the top bar's alive avatars. Unverified in game: full coverage at every aspect ratio.
- **Karma (cs2mapTTT)**: a script's state lasts one map (no file/KV storage), and controllers expose no SteamID, so per-player data that should survive a reconnect is kept by player name. Apply round changes at the next round start so mid-round values don't leak information.

- **`SetModelScale` to size a pooled prop to a thing of variable length** (Space Racer v0.7.0): a wall of light is one slab model (180 units
  long) scaled to its segment's length with `ent.SetModelScale(len / 180)` and placed once; a 0.4-2.0 range keeps the slab's height sane.
  Set it back to 1 before returning the prop to the pool, or the next user of that prop is scaled too.

- **A FOLLOW_POSITION camera orbits with the eye pitch**, so looking up swings it down behind the followed point, into the ground, and
  `clipCameraOffset` then parks it inside the player's own model. Past a few degrees of up-look, counter-rotate the offset you send so
  only the view turns: with d = the excess up-look, `back' = back cos d - up sin d`, `up' = back sin d + up cos d` (resend every tick
  while it changes). Keep `up` large enough that the model's head sits ~10 deg under the screen centre, or targets just below the
  horizon hide behind it (IRONFRAME 90_main.js `personAfterTick`, 10 Nov 2026; maths checked offline, not yet seen in game).
- **A heightfield measured from above is the TOP surface.** Blending it bilinearly makes a phantom ramp from every roof down to the
  street and a solid block under every bridge deck; projectiles, sight lines and aim rays tested against it burst in mid-air beside
  towers and under decks. Use it only away from structures and let a world trace decide near them (IRONFRAME `nav.heightOpen`).
- **A scripted character's collision sweep must ride above its step height.** A body sphere a few units over the feet turns every kerb
  into a wall; lift it by the step height, let a ground trace step the character up, and ease the step visually. After a wall contact
  sweep every tick: skipping ticks for slow movers lets them creep into the wall, and a sweep that starts in solid returns fraction 0
  for every direction (the character is pinned) unless you handle `startedInSolid` (IRONFRAME 20_mech.js, 10 Nov 2026).
- **A homing missile cannot hit inside its own turn circle** (speed / turn rate in rad/s: 4 300 u/s at 120 deg/s is 2 050 u). A vertical
  launch needs a slow, agile turn-over phase before it accelerates, or it circles over every near target (IRONFRAME 40_combat.js).

## Learned by cs2-map-mcp (v1.5.1, Nov 2026; their in-game findings, not yet seen in our maps)

From [cs2-map-mcp](https://github.com/Rmgs123/cs2-map-mcp)'s `docs/tools/pitfalls.md` (Rmgs123, MIT). Calls checked against `create/test/point_script.d.ts` on 14 Dec 2026.
- **One handler per script input name.** A second `OnScriptInput` for the same name is refused; the only sign is an `already registered`
  console line at map load. Scan the load output for it (and for stack traces) after adding inputs.
- **Call `SetThink` once.** A second `SetThink` (for example at every round start) prints `Callback "Think" already registered`; seen in game on 23 Dec 2026,
  harmless there. Register the function once when the script activates, and after that only move the time with `SetNextThink`.
- **Eye angles of a parented player:** `GetEyeAngles()` is world space (the typings say so), `SetEyeAngles()` is relative to the parent. Turn
  target views into the parent's frame, unparent before restoring world angles, and test every vehicle parked at a yaw other than 0 (at yaw 0
  both agree and the bug hides). Don't clamp a rider's view by writing eye angles every tick: the view creeps at the limit.
- **Shots:** `OnBulletImpact` can arrive before its `OnGunFire`. Pair them by game time, never by order (pairing by order gave a fake 73 degree
  error on a moving vehicle).
- **Boarding / hull checks:** start the hull trace 2 units over the feet and ignore `weapon_*` / `item_*` hits (a dropped gun or the bomb at a
  door refused entry at random); log what blocked each refusal.
- **Joining mid-round:** after `jointeam` the player is dead until the next round (`mp_restartgame 1`, wait 3 s in tests). Bots as riders need
  `bot_stop 1`, `bot_crouch 1` and a spawn point each.
- **env_fade on one player** that stays faded can't be lifted; renew a held fade every 0.5 s instead.
- **Probes that set `mat_fullbright 1`** leave it on for later frames: set it back explicitly.
