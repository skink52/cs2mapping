# First CS2 test (mg_cs16 v0.1.0)

Not run in CS2 yet. After building the map: `map mg_cs16` with bots (`bot_quota 10` for one map, `bot_quota 30` for two,
`bot_quota 50` for three). The console shows `[cs16] v0.1.0 ready: de_dust2, de_train, de_nuke` when the script loads,
and `[cs16] script time: ...` once a minute. After changing the script or HUD, reload the map fully (`disconnect`, then `map`).

## Arena addons (cs16_dust2, cs16_train, cs16_nuke; 5 Dec 2026)

`map cs16_dust2` (then train, nuke). The console shows `[cs16] ... ready: de_dust2 lower, de_dust2 upper`.
- [ ] `bot_quota 10`: everyone in the lower arena; `bot_quota 40`: both arenas run, teams split evenly, each round ends when both are decided.
- [ ] Both bomb sites work in each arena (plant, defuse, explode); the HUD C4 icon blinks in a site.
- [ ] Nothing of the other arena shows or can be reached; the sky looks right in both.
- [ ] `!lower` / `!upper` move you next round; `!maps` says who plays where.
- [ ] 1.6 gun models (23): first and third person, in the hand, mag drops on reload, dropped guns on the floor.
- [ ] Guns lit in shade and in sun (probe voxels 24 u); note `getpos` of a spot where a gun goes dark.
- [ ] Player models: shoulders level with the neck base, no lump at the back of the neck (all 8 classes).
- [ ] Bots leave spawn and play the map in both arenas.
- [ ] `bot_quota 10`, then join: a bot leaves as you take a team (`bot_quota_mode fill`).
- [ ] `/buy ak47`, `/hud classic`, `/maps`, `/help` work like the `!` forms (on the Slime server too, through SlimeMG).
- [ ] Galil and MAC-10: the mag comes out in the hand on reload and a mag drops.
- [ ] CS:S Elites: both guns in the hands (first and third person), slides move when firing, mags drop on reload.
- [ ] CS:S HE / flash / smoke: in the hand, the pin and lever come off when thrown, the thrown grenade looks right.
- [ ] CS:S C4: in the hand, planting animation, the planted bomb on the ground.
- [ ] 1.6 knife on the default CT and T knife (first and third person). A player with an inventory knife keeps it; `/knife` gives
      the 1.6 knife now and every spawn, `/knife` again gives the own knife back next spawn. Does the knife look 1.6 in first person?
- [ ] (6 Dec, r4) `/knife` with an inventory knife equipped: the 1.6 knife now comes as the Classic Knife class
      (`weapon_knife_css`, its kill feed icon is the Classic Knife's). If you still get your own knife, say so: CS2 would then
      swap that class too, and only a plugin can give it.
- [ ] (r4) C4 plants in both sites of both arenas (the site triggers were never touchable before).
- [ ] (6 Dec, r9) Radar: standing on B (dust2: the tunnels site, west) the minimap says B, on A it says A, on all three maps (r5-r7
      swapped with two copies; r9 is one arena per map, so two bomb targets as in Valve's maps). Planting works on both sites.
- [ ] (r9) One arena per map, up to 32 v 32: everyone spawns in the same map, enough spawns at 32 a side; no map change after 10 rounds.
- [ ] (r8) Flashbang, HE and smoke grenade: no invisible faces in first person.
- [ ] (r6) Glock: one shot sounds like one shot, a burst like three (it played 1.6's burst sound for every bullet).
- [ ] (r5) Upper arena straight above the lower one again, far up (dust2 10752 u, train 12288 u, nuke 22016 u apart; nuke's
      lower copy 7680 u below its 1.6 height): no shadows of the other copy on either arena, the lower copy's daylight looks
      the same as the upper's, and the full-detail radar is right in both.
- [ ] (r7) Player shoulders 3 u higher than r4 (1.5 in r5; heads still looked slightly long). Too much / too little?
- [ ] (r12) FAMAS: no see-through gap on the handguard from the grip to the trigger (player's side); Galil the same.
- [ ] (r13) Flashbang and smoke: the can is solid and round all the way round in your hand (r12's strip stuck out); HE the same.
- [ ] (r13) AUG / SG 553: right click does nothing (no zoom), normal walk speed, shots come from the gun.
- [ ] (r11) Press F while the class menu is up (in the buy zone): the buy menu opens and you wear a random model of your team.
- [ ] (r10) Heads 2 u lower (shorter neck) and shoulders 4 u up: heads no longer look long; no gap or stretch at the collar, head hits still land.
- [ ] (r4) Player heads: neck no longer long (all 8 classes).
- [ ] (r4) CS2's HUD only, the 1.6 buy / class / radio menus and centre messages still show; `!hud raised` brings the 1.6 HUD back.
- [ ] (r7) Galil and FAMAS: no see-through side from any angle (r5 showed the inside of the far wall; the missing near side is now
      mirrored from the far one).
- [ ] (r4) AUG and M4A1: only the mag leaves on reload (scope, handle, grip stay).
- [ ] (r4) AUG and SG 553 zoom like 1.6: the view narrows, the gun stays where it is, no blur.
- [ ] (r4) P2000 (CT inventory pistol): the 1.6 USP without silencer, mag drops on reload.

## Things only CS2 can answer (the script has a setting for each)

1. **Damage numbers.** `DEBUG_DAMAGE: true` prints every hit. An AK-47 body shot at close range on someone without
   armour should take 36, a headshot 144. If headshots take 4x too much (576), CS2 multiplies the returned damage by the
   hit group again: set `CS2_REAPPLIES_HITGROUP: true`.
2. **Round results.** The console prints `[cs16] CS2 round end: team N, reason R` after each round; a `WARNING: expected
   ...` on that line means CS2 read the script's result differently. Wins are sent as 9 (T) / 8 (CT). A draw tries 10,
   then 2 (`DRAW_REASONS`); if a draw gives the round to a side, swap them. `EXACT_END_REASONS: true` would send
   bombed / defused / saved (1 / 7 / 12) so CS2's own win panel names the reason; try it once wins work.
3. **Two bombs at once.** With two or three maps running, can a second map's bomb be planted while one is already
   planted? If not, the bomb rounds need a scripted bomb (tell me).
4. **Menu clicks.** Does F open the buy menu with a mouse cursor, and do clicks buy? Does hovering a row show the 1.6
   picture and description on the right? If clicks don't work: `MENU_MOUSE: false` (W / S / E / R instead).
   Does CS2's B key open anything (with "Nobody can buy" in the map)?
5. **Radio sounds** ("Go go go", "Terrorists win"): heard by you only, once, not by the whole server.
6. **Player models.** The map build compiles `models/player/cs16/*` (a hidden prop of each sits under the map). Pick
   each class in the class menu: the 1.6 model should stand, run, crouch and hold weapons with CS2's animations, with
   no stretched or missing parts; shots should hit where the body is. If a model shows as an error, open its `.vmdl`
   in ModelDoc and check the compile messages; `MODELS_16: false` goes back to CS2 agents.
   In first person the hands should be 1.6's (black fingerless gloves, bare forearms) gripping CS2's guns, fingers
   wrapped around the grip, and the forearm ending under a rolled-up sleeve at the elbow. Players with a glove skin
   equipped may see their CS2 gloves instead (CS2 swaps those in itself).
   The bomb carrier should wear the 1.6 bomb pack and CTs with a defuse kit the kit: the script swaps to a second copy
   of the model (`<class>_pack.vmdl`) when that changes. If the swap disturbs the player (a twitch, a weapon reset),
   set `PACKS_16: false`.
7. **cvars**: `sv_jump_impulse`, `sv_accelerate` and the `mp_` settings set by the script take (`sv_jump_impulse` in the
   console should say 268.33).
8. **Vis.** The build should spend much less time in vis than before: half of the surface vis works through (mostly sky
   hidden inside 1.6 sky brushes) and more than half of the Low hint volume are gone. Walk each map: nothing should pop in or out
   of view, and the sky should never show a hole or the wrong sky. If something does, note where: the Low hint boxes
   (`visibility_hint`, vis group `cs16_gen`) can be widened.
9. **1.6 sounds compile.** If Hammer's build log complains about a `sounds/cs16/*.wav`, the extra data block the
   file transfer adds at the end of each wav is the suspect (the sound itself is untouched).

## Checklist

- [ ] Spawns: everyone lands on their map's spawns (top line says which map); 2 or 3 maps with enough bots.
- [ ] 1.6 HUD (off by default since 6 Dec; `!hud raised` / `!hud classic`): health, armour, timer (hidden after the bomb is
      planted), money with +/-, ammo with the ammo icon; buy zone / C4 / defuser icons. Shown over CS2's HUD in a sensible place?
- [ ] Buy menu: categories, team-only weapons, prices, "insufficient funds", buy time message after 90 s, rebuy.
      A bought gun has one magazine; primary ammo fills it.
- [ ] Money: +300 kills, round rewards next round, loss bonus.
- [ ] Rounds: elimination, bomb, defuse, time up (CTs win); with several maps the round ends when all are decided and
      CS2's score goes to the side with more maps.
- [ ] Knife: slash 15/20, stab 65, 195 from behind. HE grenade up to ~100. Falls hurt from lower heights than CS2.
- [ ] Sounds: 1.6 guns, knife, grenades, C4 beeps / plant / defuse / explosion.
- [ ] Bots buy and plant.
- [ ] Doors open (train, nuke), ladders climb, crates break when the bomb goes off.
- [ ] Radar shows the map you play on; the loading screen shows the 1.6 pictures; the map icon in the map list.
