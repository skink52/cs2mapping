# mg_trenchwarfare: quick HUD test (13 Dec 2026)

**What was fixed:** the briefing "orders" card (FIELD MESSAGE / your role / "Moving up in Xs") could stay stuck on screen after
joining. It should now always disappear when you move up to the trench, and never stay longer than about 20 seconds.

**On the server, please try:**
1. Join the map. Wait in the briefing room until it says "Moving up in 0s". **The card should vanish as you're moved to the trench.**
2. Disconnect and rejoin mid-round, and check the same thing again.
3. Die a few times. After each respawn the card shows for a moment and then goes.
4. Switch roles a couple of times (`/mortar`, `/air`, `/infantry` in chat), then die and respawn.
5. While you're at it, check that nothing else stays on screen when it shouldn't:
   - cockpit dials after leaving or crashing a plane
   - the mortar plotting board after stepping away from the table
   - the green gas haze after leaving a gas cloud or dying
   - the small message pop-ups

**Report back:**
- Did anything stay on screen? If so, what, for how long, and what you'd just done. A screenshot helps.
- If whoever runs the server can see its console, look for lines starting with `[tw] HUD failsafe:` or `[tw] error in deploy`. Copy them. Those lines mean the safety net caught a problem, and they say which one.
