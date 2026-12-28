# mg_coldfront HUD

Files: `src/08_cfg_hud.js`, `src/70_hudq.js` (queue, the only file that calls the layout), `src/71_hud.js` (panels), `src/72_sight.js` (sights, lock ring, threat arcs),
`tools/cf_hud.py` (layout, css, pictures, this table), `test/test_hud.mjs`. Everything here is simulated; the new look (28 Dec evening) has not been seen in CS2 yet.

```
python tools/cf_hud.py [<addon content out>] [--slides N]     layout + css + pictures + this table + out/hud.json, then create/hud_check.py, then previews in out/hud/
node --jitless test/test_hud.mjs                              names, packed size at 64 players, queue, sights, arcs
```

## Look

One material: painted steel (`steel()`), corners cut at 45 degrees, solid, with sunk places (`well()`) for bars and numbers. Colour only says something: the side, amber = act or loading, red = danger. No stripes, rivets or wear
(skink52, 28 Dec: "opaque", "consistent theme", "classy, not too cartoony or over the top"). The strip hangs from the top edge, 900 wide, over CS2's clock, score and portraits (a custom HUD is drawn above CS2's own), so our clock is the only one.
The class card shows soldiers of his own side: `tools/class_portraits.py`; the pictures are private and stay outside the repo.

## Calls for the other parts

| Call | When | Data |
|---|---|---|
| `drawVehicle(p, d or null)` | at 8 Hz while seated; it goes off by itself 1 s after the last call | `hp` 0..1, `reload` 0..1 (1 = ready) or `heat` 0..1 for the roof gun, `limp`, `turret` = degrees LEFT of the hull's nose, `seats` = [my seat 0 driver / 1 roof gun, the other seat: 0, 1 or a name], `ammo` |
| `drawGunner(p, d or null)` | the same | `gun` 0..2, `left` s, `flares`, `hp` 0..1, `bars` = [25, 40, 105 mm] each 0..1 (1 = ready), `warn` = a missile comes, `limit` = out of arc |
| `drawSight(p, s or null)` | every 2nd tick while aiming; off after 0.6 s without a call | `cam` { pos, ang, focal }, `xhair` "show" "hot" "limit" "tube" "plain" or none ("off": the player's own is there), `mark` "load" = the gun loads, `heat` 0..1, `pips` { gun, lead, lock: world points }, `lock` = what `msLock(p)` returns. The gunner's reticle is part of `drawGunner`: give no `xhair` there |
| `edgeArc(p, yawDeg, tone, secs)` | once a threat | degrees LEFT of his view; tone "shell" "tank" "missile". The same tone within 40 degrees moves the arc that is there |
| `edgeArcAt(p, pos, tone, secs)` | once a threat | the arc keeps pointing at the place while he turns |

`focal` is px per unit of view tangent on a 1080 high screen: 540 / tan(half the vertical field of view). `CONFIG.HUD.SIGHT.FOCAL` 720 is CS2's normal view.

Marks lie on a grid of 12 px (`SIGHT.STEP`). The gun's mark is a small crosshair, so a third panel inside it (`cf_p_gun_f`, 36 classes) adds the rest in steps of 2 px (`SIGHT.FINE`): it is within 1 px of its
place, and coarse and fine step glide at the same even speed (0.06 s, sent 16 times a second).

## How full is a layout copy

One `custom_hud_layout` holds **98,304 bytes** for all its players, past that the server crashes; about 480 KB in all layouts together is safe for somebody who joins (measured on a server, 27 Dec 2026, `create/test/hud64.mjs`).
The 16 KB believed until then were wrong. **32 copies, `slot % 32`, so 2 people a copy at 64**; the script stops itself at `BYTES` 40,000. With 64 people for an hour the fullest copy holds 8.1 KB, all together 195 KB, nothing refused (28 Dec, simulated).
The table below was made with the old limit of 12.5 KB.

**A class entry (slot, panel, class) is never freed** while the map runs: off, `ResetForPlayer` or another man on the slot only changes its value (read from CS2's files for mg_monsoon, 26 Dec 2026).
Until then the script believed that a reset empties a man's share, and its count was too low. Now `70_hudq.js` counts every entry that ever was (`hqSeen`): id and class names once (length + 2), 5 B a class entry
(a guess, 4 to 6), 6 B and its letters a text. A man on the slot of one who left costs nothing new.

Simulated with 64 people for 45 minutes, crews in all vehicles, a man leaving every 20 s (`node test/sim_hud_size.mjs map=<layout.json>`):

| Copies | Fullest copy | Writes refused |
|---|---|---|
| 8 | at the limit after 10 min, 13.3 KB | 337,000 |
| 16 | 12.5 KB | 20,000, from minute 15 on |
| 24 | 10.6 to 10.9 KB | 3,000 to 3,800, from minute 25 on |
| **32** | **9.3 to 9.9 KB** | 0 and 18 |

The limit is `BYTES`. Past 60 % hidden panels lose their texts; past 80 % cosmetic texts wait and the sight's marks keep to the nearest step they have used before (`hqStep`), which costs nothing new;
at the limit only warnings and shrinking writes go out. The layout has 166 panels, so a client holds about 5,300; what that costs was not measured. If it must become smaller: send the strip at the top
(flags, tickets, clock: about 140 entries a man, the same for everybody) with `SetHasClass` once a copy.

`observable 0` on every copy: with 1 a man who watches another one (dead, spectator, no side yet) keeps that man's class menu and clock on his screen until he reconnects (seen on mg_monsoon by two players). A pure spectator
does not see the HUD of the man he watches.

## Look

Flat dark plates, bone white, West blue, East ochre, one alarm red. Stencil letters are pictures (`Art.stencil`: Bahnschrift with cut bridges); changing text is CS2's own Stratum2.
West is left and East right on the strip, as on the map. Nothing of ours sits under CS2's chat, kill feed, team counter or health at 4:3, 16:9 and 21:9, except thin gunship frame corners and rim arrows.
The HUD hides under the scoreboard, the team menu and CS2's end screen.

## Panels

<!-- HUD-CONTRACT-BEGIN -->
Written by `tools/cf_hud.py`: 90 panels with an id, 412 class names.

| Id | Kind | Classes | One of | Longest text | What |
|---|---|---|---|---|---|
| `cf_root` | panel | `on` |  |  | everything (always visible; the class has no style) |
| `cf_obj` | panel | `show` | `me_e` `me_w` |  | strip; me = his side |
| `cf_flag_a` `cf_flag_b` `cf_flag_c` `cf_flag_d` `cf_flag_e` | panel | `contest` `here` | `own_e` `own_w` `own_n` `locked`; `c0`-`c10`; `by_e` `by_w` |  | flags a to e: owner, capture in tenths, who captures |
| `cf_tk_e` | text | `bleed` |  | 854 | tickets |
| `cf_tk_w` | text | `bleed` |  | 854 | tickets |
| `cf_tb_e` | panel |  | `w0`-`w20` |  | ticket bar |
| `cf_tb_w` | panel |  | `w0`-`w20` |  | ticket bar |
| `cf_clock` | text |  |  | 30:00 | time left |
| `cf_air` | panel | `call` | `air_e` `air_w` |  | a gunship is up; call = on its way |
| `cf_cap` | panel | `show` `contest` | `la` `lb` `lc` `ld` `le`; `own_e` `own_w` `own_n` `locked`; `by_e` `by_w` |  | the flag he stands at |
| `cf_cap_bar` | panel |  | `w0`-`w20` |  | capture |
| `cf_tag` | text | `on` |  | INFANTRY | his class |
| `cf_streak` | text | `on` |  | 12 | kills since his last death |
| `cf_prompt` | panel | `show` |  |  | use point |
| `cf_prompt_key` | text |  |  | E |  |
| `cf_prompt_text` | text |  |  | (HOLD)  SABOTAGE |  |
| `cf_hold` | panel | `show` |  |  | key held |
| `cf_hold_text` | text |  |  | ROOF GUN |  |
| `cf_hold_bar` | panel |  | `w0`-`w20` |  |  |
| `cf_toast` | panel | `show` | `n0` `n1` `n2` |  | short message |
| `cf_toast_text` | text |  |  | F  GALIL SNIPER RIFLE |  |
| `cf_ann` | panel | `show` `solo` | `k_round` `k_good` `k_bad` `k_warn`; `n0` `n1` `n2` |  | announcement; n = width; solo = no second line |
| `cf_ann_title` | text |  |  | E TAKEN BY WEST |  |
| `cf_ann_sub` | text |  |  | EAST 12 : 10 WEST |  |
| `cf_feed_1` | text | `show` | `t_e` `t_w` `t_n` | EAST: 100 TICKETS LEFT | event lines |
| `cf_feed_2` | text | `show` | `t_e` `t_w` `t_n` | EAST: 100 TICKETS LEFT |  |
| `cf_feed_3` | text | `show` | `t_e` `t_w` `t_n` | EAST: 100 TICKETS LEFT |  |
| `cf_brief` | panel | `show` | `k0` `k1` `k2` `k3`; `at_base` `at_a` `at_b` `at_c` `at_d` `at_e`; `ce` `cw` |  | briefing: class picked, deploy place picked, whose portraits |
| `cf_brief_class` | text |  |  | INFANTRY |  |
| `cf_brief_gun` | text |  |  | GALIL AR |  |
| `cf_brief_count` | text |  |  | 28 | seconds to deploy |
| `cf_brief_n1` | text | `full` |  | 32/32 | men of the class / limit |
| `cf_brief_n2` | text | `full` |  | 5/5 |  |
| `cf_brief_n3` | text | `full` |  | 4/4 |  |
| `cf_brief_n4` | text | `full` |  | 4/4 |  |
| `cf_brief_does` | text |  |  | F  AMMO CRATE | the box this class puts down |
| `cf_sp_a` `cf_sp_b` `cf_sp_c` `cf_sp_d` `cf_sp_e` | panel | `open` |  |  | flags a to e as deploy places |
| `cf_veh` | panel | `show` `limp` `low` `ready` `bike` `gun` |  |  | tank; bike = a motorbike, gun = he sits behind and shoots |
| `cf_veh_hp` | panel |  | `w0`-`w20` |  | hull |
| `cf_veh_reload` | panel |  | `w0`-`w20` |  | gun, or heat of the roof gun |
| `cf_veh_turret` | panel |  | `r0`-`r47` |  | r24 = straight ahead, 7.5 degrees a step clockwise |
| `cf_veh_seats` | panel |  | `s0e` `s0f` `s1e` `s1f` |  | my seat (0 driver, 1 roof gun), the other one empty / full |
| `cf_veh_ammo` | text |  |  | 200 |  |
| `cf_veh_mate` | text |  |  | Wolfgang1987 | who sits in the other seat |
| `cf_gun` | panel | `show` `warn` `limit` `short` | `g0` `g1` `g2`; `f0` `f1` `f2` |  | gunship sight: gun, flares left; warn = missile, limit = out of arc, short = under 10 s |
| `cf_gun_left` | text |  |  | 1:00 | time on station |
| `cf_gun_hp` | panel |  | `w0`-`w20` |  | aircraft |
| `cf_gun_b0` | panel |  | `w0`-`w20` |  | 25 mm ready |
| `cf_gun_b1` | panel |  | `w0`-`w20` |  | 40 mm ready |
| `cf_gun_b2` | panel |  | `w0`-`w20` |  | 105 mm ready |
| `cf_xh` | panel | `show` | `x_show` `x_hot` `x_limit` `x_tube` `x_plain` |  | crosshair of a fixed gun, roof gun, launcher; x_plain: the tank's driver when his own does not show |
| `cf_xh_heat` | panel |  | `w0`-`w20` |  | heat under it |
| `cf_ring` | panel | `show` | `l_off` `l_seek` `l_lock`; `q0`-`q10` |  | launcher lock ring |
| `cf_p_gun` | panel | `show` | `x0`-`x114` |  | red crosshair: where the round lands |
| `cf_p_gun_y` | panel |  | `y0`-`y62`; `d0`-`d7` |  |  |
| `cf_p_gun_f` | panel |  | `f0`-`f35`; `load` |  | the rest of its place, 2 px steps; load = the gun loads |
| `cf_p_lead` | panel | `show` | `x0`-`x114` |  | mark: aim here |
| `cf_p_lead_y` | panel |  | `y0`-`y62`; `d0`-`d7` |  |  |
| `cf_p_lock` | panel | `show` | `x0`-`x114` |  | mark: the missile's target |
| `cf_p_lock_y` | panel |  | `y0`-`y62`; `d0`-`d7`; `l_seek` `l_lock` |  |  |
| `cf_arc_1` | panel | `show` | `a0`-`a23`; `a_shell` `a_tank` `a_missile` |  | threat arc; a12 = ahead, 15 degrees a step clockwise |
| `cf_arc_2` | panel | `show` | `a0`-`a23`; `a_shell` `a_tank` `a_missile` |  |  |
| `cf_arc_3` | panel | `show` | `a0`-`a23`; `a_shell` `a_tank` `a_missile` |  |  |
| `cf_end` | panel | `show` | `win_e` `win_w` |  | end of a round |
| `cf_end_title` | text |  |  | EAST WINS |  |
| `cf_end_sub` | text |  |  | EAST 854 : 854 WEST |  |
| `cf_end_me` | text |  |  | YOU  38 KILLS  12 FLAGS |  |
| `cf_end_1` | text |  | `t_e` `t_w` | Oberfeldwebel Schmid | name, kills, flags |
| `cf_end_k1` | text |  |  | 38 |  |
| `cf_end_f1` | text |  |  | 12 |  |
| `cf_end_2` | text |  | `t_e` `t_w` | Oberfeldwebel Schmid |  |
| `cf_end_k2` | text |  |  | 38 |  |
| `cf_end_f2` | text |  |  | 12 |  |
| `cf_end_3` | text |  | `t_e` `t_w` | Oberfeldwebel Schmid |  |
| `cf_end_k3` | text |  |  | 38 |  |
| `cf_end_f3` | text |  |  | 12 |  |
| `cf_end_4` | text |  | `t_e` `t_w` | Oberfeldwebel Schmid |  |
| `cf_end_k4` | text |  |  | 38 |  |
| `cf_end_f4` | text |  |  | 12 |  |
| `cf_end_5` | text |  | `t_e` `t_w` | Oberfeldwebel Schmid |  |
| `cf_end_k5` | text |  |  | 38 |  |
| `cf_end_f5` | text |  |  | 12 |  |
<!-- HUD-CONTRACT-END -->
