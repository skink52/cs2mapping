# CS2 tests (cs16_dust2, cs16_train, cs16_nuke)

Not all run in CS2 yet. `map cs16_dust2` (then train, nuke) with bots (`bot_quota 10`). One arena per map since r9 (6 Dec 2026),
up to 32 v 32. Rows ticked on 20 Dec 2026 were confirmed in game by skink52 (AUG / SG 553 with no zoom accepted). After changing the script or HUD, reload the map fully (`disconnect`, then `map`).

## Arena addons

- [x] (r9) One arena per map, up to 32 v 32: everyone spawns in the same map, enough spawns at 32 a side; no map change after 10 rounds.
- [ ] Both bomb sites work (plant, defuse, explode); the HUD C4 icon blinks in a site.
- [x] (r9) Radar: standing on B (dust2: the tunnels site, west) the minimap says B, on A it says A, on all three maps. Planting
      works on both sites.
- [x] (r15) nuke: guns no longer dark in sunlit places (4 of its 6 probe tiles were baked inside out).
- [x] (r15) dust2: guns no longer dark out of the B tunnels onto the site (skink52, 7 Dec: fixed by the sky change).
- [ ] (r15) The sky looks as before on all three maps (CS2's sky on the toolsskybox faces now, no moondome faces): no holes,
      no grey or black patches where the sky was.
- [ ] (r18) Player models (all 8 classes, with and without the pack): the 1.6 body in its own proportions, no stretched neck or
      sunk shoulders; the gun in the visible right hand, left hand on the fore grip; death ragdolls drop like stock agents.
- [ ] (r18) Hit boxes on the visible body: `sv_showhitregistration 1`, head shots on the head register as head.
- [ ] (r18) First-person arms are still the 1.6 hands (fingerless gloves, bare forearms), as before r18.
- [ ] Bots leave spawn and play the map.
- [ ] `bot_quota 10`, then join: a bot leaves as you take a team (`bot_quota_mode fill`).
- [ ] `!buy ak47`, `!hud classic`, `!help` work (on the Slime server too).
- [ ] 1.6 gun models (23): first and third person, in the hand, mag drops on reload, dropped guns on the floor.
- [ ] Galil and MAC-10: the mag comes out in the hand on reload and a mag drops.
- [x] (r12) FAMAS and Galil: no see-through gap on the handguard from the grip to the trigger (player's side), nor from any angle.
- [ ] (r4) AUG and M4A1: only the mag leaves on reload (scope, handle, grip stay).
- [x] (r13) AUG / SG 553: right click does nothing (no zoom), normal walk speed, shots come from the gun.
- [ ] (r4) P2000 (CT inventory pistol): the 1.6 USP without silencer, mag drops on reload.
- [x] (r6) Glock: one shot sounds like one shot, a burst like three.
- [ ] CS:S Elites: both guns in the hands (first and third person), slides move when firing, mags drop on reload.
- [ ] CS:S HE / flash / smoke: in the hand, the pin and lever come off when thrown, the thrown grenade looks right.
- [x] (r13) Flashbang and smoke: the can is solid and round all the way round in your hand, no invisible faces; HE the same.
- [ ] CS:S C4: in the hand, planting animation, the planted bomb on the ground.
- [x] (r17) Round end: "Terrorists win" / "Counter-Terrorists win" / "Round draw" heard once (CS2's announcer); "Bomb has been
      planted" and "Bomb has been defused" once too.
- [ ] (r16) 1.6 knife on the default CT and T knife (first and third person); an inventory knife keeps its own look. `!knife`
      does nothing now (removed: it took the knife away and gave nothing back).
- [ ] (r10, not confirmed by skink52 20 Dec 2026: being redone, see r18) Player models (all 8 classes): heads 2 u lower (shorter neck) and shoulders 4 u up; heads no longer look long, no gap
      or stretch at the collar, no lump at the back of the neck, head hits still land.
- [x] (r11) Press F while the class menu is up (in the buy zone): the buy menu opens and you wear a random model of your team.
- [ ] (0.2.4) **E is the buy key.** In a buy zone E opens the buy menu, E again closes it (or only CANCEL, while the cursor is on?); holding E does not make it flicker; walking out closes it. E on a gun on the ground takes the gun, on a door
      opens the door, beside the bomb defuses: no menu. F only inspects. The class menu open: E puts the buy menu over it and he wears a random model.
- [ ] (r4) CS2's HUD only, the 1.6 buy / class / radio menus and centre messages still show; `!hud raised` brings the 1.6 HUD back.

## Things only CS2 can answer (the script has a setting for each)

1. **Damage numbers.** `DEBUG_DAMAGE: true` prints every hit. An AK-47 body shot at close range on someone without
   armour should take 36, a headshot 144. If headshots take 4x too much (576), CS2 multiplies the returned damage by the
   hit group again: set `CS2_REAPPLIES_HITGROUP: true`.
2. **Round results.** The console prints `[cs16] CS2 round end: team N, reason R` after each round; a `WARNING: expected
   ...` on that line means CS2 read the script's result differently. Wins are sent as 9 (T) / 8 (CT). A draw tries 10,
   then 2 (`DRAW_REASONS`); if a draw gives the round to a side, swap them. `EXACT_END_REASONS: true` would send
   bombed / defused / saved (1 / 7 / 12) so CS2's own win panel names the reason; try it once wins work.
3. **Menu clicks.** Does E open the buy menu with a mouse cursor, and do clicks buy? Does hovering a row show the 1.6
   picture and description on the right? If clicks don't work: `MENU_MOUSE: false` (W / S / E / R instead).
   Does CS2's B key open anything (with "Nobody can buy" in the map)?
4. **Radio sounds** ("Go go go", "Fire in the hole"): heard by you only, once, not by the whole server. The round result, plant
   and defuse lines are CS2's announcer since r17 (`RESULT_RADIO: false`).
5. **Player models.** The map build compiles `models/player/cs16/*` (a hidden prop of each sits under the map). Pick
   each class in the class menu: the 1.6 model should stand, run, crouch and hold weapons with CS2's animations, with
   no stretched or missing parts; shots should hit where the body is. If a model shows as an error, open its `.vmdl`
   in ModelDoc and check the compile messages; `MODELS_16: false` goes back to CS2 agents.
   In first person the hands should be 1.6's (black fingerless gloves, bare forearms) gripping CS2's guns, fingers
   wrapped around the grip, and the forearm ending under a rolled-up sleeve at the elbow. Players with a glove skin
   equipped may see their CS2 gloves instead (CS2 swaps those in itself).
   The bomb carrier should wear the 1.6 bomb pack and CTs with a defuse kit the kit: the script swaps to a second copy
   of the model (`<class>_pack.vmdl`) when that changes. If the swap disturbs the player (a twitch, a weapon reset),
   set `PACKS_16: false`.
6. **cvars**: `sv_jump_impulse`, `sv_accelerate` and the `mp_` settings set by the script take (`sv_jump_impulse` in the
   console should say 268.33).
7. **Vis.** The build should spend much less time in vis than before: half of the surface vis works through (mostly sky
   hidden inside 1.6 sky brushes) and more than half of the Low hint volume are gone. Walk each map: nothing should pop in or out
   of view, and the sky should never show a hole or the wrong sky. If something does, note where: the Low hint boxes
   (`visibility_hint`, vis group `cs16_gen`) can be widened.
8. **1.6 sounds compile.** If Hammer's build log complains about a `sounds/cs16/*.wav`, the extra data block the
   file transfer adds at the end of each wav is the suspect (the sound itself is untouched).

## Checklist

- [ ] 1.6 HUD (off by default since 6 Dec; `!hud raised` / `!hud classic`): health, armour, timer (hidden after the bomb is
      planted), money with +/-, ammo with the ammo icon; buy zone / C4 / defuser icons. Shown over CS2's HUD in a sensible place?
- [ ] Buy menu: categories, team-only weapons, prices, "insufficient funds", buy time message after 90 s, rebuy.
      A bought gun has one magazine; primary ammo fills it.
- [ ] Money: +300 kills, round rewards next round, loss bonus.
- [ ] Rounds: elimination, bomb, defuse, time up (CTs win).
- [ ] Knife: slash 15/20, stab 65, 195 from behind. HE grenade up to ~100. Falls hurt from lower heights than CS2.
- [ ] Sounds: 1.6 guns, knife, grenades, C4 beeps / plant / defuse / explosion.
- [ ] Bots buy and plant.
- [ ] Doors open (train, nuke), ladders climb, crates break when the bomb goes off.
- [ ] The loading screen shows the 1.6 pictures; the map icon in the map list.
