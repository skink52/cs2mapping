# mg_coldfront, layout change 2: what four critics, the border and the rail session found

Written by Claude (AI), 23 Dec 2026. Simulated on grey boxes: 58 of 58 hard checks (advice 14 of 18, as before), walking and tank times unchanged. Nothing seen in CS2.
No building, road or flag centre moves. Units are Hammer units (u).

| Entry | Before | Now | Why |
|---|---|---|---|
| `walls.f_b5_e.gaps` | 130 wide | 260 wide at (2130, -2500) | West's deploy groups at D were plugged by the wagon `D_sid4`: 9 to 11 s to the flag, now 6 to 7 |
| `flags.D` spawn, West | (2204, -2668) | (2188, -2940) | seen by tanks through the wider gap |
| `buildings.NE2.ruin.walls` | line to (1044, 485) and two stubs | line [[930, 359], [970, 403]], stubs gone | the alley from C to E was 26 u wide, a man is 32 |
| `bollards` new | | `gun_w`, `gun_e`, `strip_e` | tanks could park on both AA guns' racks and in a men's gap of the East base |
| `bollards.stop_4` | to (665, -2195) | to (632, -2175) | street 240 u wide, now 268 |
| `bollards.stop_3` | five posts, two of them inside the coach `night_2` | `stop_3` (y -612 to -664) and `stop_3n` (y -404 to -456) | the coach closes the middle |
| `racks.rack_D` | (1475, -1650) | (1395, -1794), inside the goods shed | stood in a tank's way |
| `canopies.D_signals` | x from 1500 | x from 1380 | its legs closed `yard_street` to tanks |
| `lamps.lamp_B` | (-1716, 1868) | (-1846, 1850) | stood in the road; now beside B's flag pole |
| `bridges.ferry_bridge` | rail 40, open | sides boarded, 60 high (`rail: false`) | 910 u without any cover |
| `canopies.B_drying.clear` | 118 | 132 | too low for a man on the stairs of the border kit |
| `canopies.net_E_e2` new | | (1940, 1664) to (2210, 1775), 132 clear, net on poles | East's deploy group at E was open to the gunship |
| `flags.E` spawns | (1924, 724), (1968, 1684) | (2148, 876) in the garage, (2052, 1572) in the customs hall | seen by tanks |
| `flags.B` spawn, East | (-1948, 2796) | (-1972, 2852) | same |
| `flags[].pole`, `pole_h` new | the flag's centre | A (-2560, -1120) 460; B (-1870, 1850) 460; C (0, 0, 480) 140 on the town hall ridge; E (2300, 1240, 230) 200 on the canopy; D unchanged | A and C could be seen from nowhere |
| `buildings.A_house.upper_shut` new | | (-2457, -930), (-2252, -930) | two upper windows saw 88 and 93 % of flag A: closed shutters |
| `light.sun.yaw` | 205 | 130 | it shone along the line between the bases, into one team's eyes |
| `edge`, four entries "spruce wood" | no fence | double mesh fence 150 u with mine signs, wood behind | an invisible wall for 3,450 u |
| `vista` houses | (2900, 3700) | (2480, 4250) | a barn stood in the mine fence |

## For the model branches

- **Rail:** legs of `D_signals` only at x 1389 / 1781, y -1566 / -1474; of `D_gantry` only at x 1399 / 1821, y -1791 / -1629. The corner of the goods shed at (1395, -1794) and the gap at (2130, -2500) stay free. `stop_3` as above.
- **Border:** legs of `B_hall` only at x -1794 / -1436, y 1561 / 1699. A pole foot on the E canopy at (2300, 1240). Net `net_E_e2` at the customs hall. The deploy points (2148, 876) in the garage and (2052, 1572) in the hall stay free. The weir and `tanner_bridge` get a real iron handrail, 40 high.
- **Market:** a pole foot on the town hall ridge at (0, 0, 480), 140 high.
- **Farm:** the two shutters, the pole at (-2560, -1120).
- **Do not:** a west door in `E_garage`, a shorter `E_sl6`, pad 1 at (3980, 2580). Each opens deploy points to tanks or puts a tank into a wall.
