# Trench Warfare: test sheet for the build of 24 December 2026, evening

AI-generated (Claude) for skink52. About 25 minutes. The full list stays in [TESTING.md](TESTING.md).

**Write down only what is wrong**, with the position (`getpos`). What you don't mention counts as good. Short on time: parts A, B and D.

**Start:** CS2 with the Workshop Tools on `mg_trenchwarfare`, wait a few seconds, then in the console `map mg_trenchwarfare`, `sv_cheats 1`.
Bots are off. For targets: `bot_add` a few times.

## A. Hands and guns
1. **Hands:** pistol, rifle and knife on both sides. Fingers and thumb where they belong?
2. **Every gun in the hand:** grip, bolt, magazine while reloading. British: Lee-Enfield, Colt 1911, Winchester 1907. German: Gewehr 98, Luger, Mondragon.
3. **Colt 1911:** still too small now that the hands are right?

## B. Trenches
4. **Two ways to the rear trench**, one at each end, instead of one in the middle. Run both on both sides, standing and crouched. The bend in the British south one (`setpos 1850 -704 -5`) had a barrel in the way until this evening.
5. **The south end:** a fall of earth and timber closes the trench. Does it still look as if you could jump over it?
6. **The iron sheet at 1667, 796** no longer sticks out. Any other loose end in the way?
7. **Signs:** old and hand-painted enough? Does each arrow point the right way? The boards at the mine mouths (`setpos 2150 -790 -5; setang 5 -112 0`) stand clear of the wall posts now.

## C. Woods and beyond the edge
8. **The way to the wood** starts narrow and gets much wider. Fence and wire in line, and is there cover on the way (log breastworks)? Can you get stuck in a hole anywhere?
9. **In the wood:** the gun nests, cover and wrecks. Your rock is gone, because the crater under it is filled. Do you miss it?
10. **Past the edge of play:** telegraph poles go on without a gap; guns, wrecks and debris thin out slowly. From the air (0, -1500, 1500, looking south): can you still see where the playable part stops?
11. **Frame rate** from above, in the wood and in no man's land. Before: about 100, 140 and 150.

## D. Round, mortar and gas
12. **`mp_restartgame 1`**, once on foot and once in the air: you start in the briefing room with your own soldier and can move after a moment. If you had typed `!air` before, you start as a pilot.
13. **Briefing room:** nobody can hurt anybody. Read the board. Look at the gun racks. No rain in the mine. Bright enough to read by?
14. **Mortar:** 6 to 8 seconds between shots with a crew, about 10 seconds alone. The bars are small and lower down.
15. **Gas** needs two mortar kills in one life, and is lost when you die.

## E. Aircraft (`!air`)
16. **First-person view:** press E in the air. Anything of your own body in the way?
17. **Sounds:** engine without the ticking, and the new machine gun.
18. **The bomb ring:** small and sharp enough?
19. **More room:** you can fly farther before the turn back. The dirt runway runs south from the hangar: is its brown right, and do the filled shell holes look right?
20. **Two aircraft that touch** both crash. This needs a second player.

## F. Screen and sound
21. **Role card and score plank:** much smaller; CS2's own clock sits in the slot. If your HUD scale is not the standard one, does the slot still fit?
22. **Shells and mortar bombs coming in:** no more whistle. Better? Too loud, too quiet?
23. **After a restart or loading the map again:** does any sound go on that should not?

## G. Bots
24. Type `bot_path_require_reachable_goal 0` first (CS2 does not let the map set it itself), then `bot_add` or `bot_quota 24`, then `mp_restartgame 1`: only from the next round on do bots fly and man the mortars. Do they find both ways to the front, or do they jam somewhere? The frame rate with many bots will still be low.
