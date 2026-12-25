# Testing the bot nav without touching the real addon (round 9, 23 Dec 2026)

Why: the last build had 28,555 nav areas and its approach-area pass took longer than everything else. Cause and numbers: the nav report of
23 Dec (the props and walls cut the same ground into more pieces). `tools/mv_entities.py` `nav_clutter()` now also closes the cluttered
128-u cells of `tools/data/nav_clutter.json` for bots, except cells that hold a station, a base spawn, a room or a walk-on surface of the
map being generated. Expected: about 21,000 to 22,000 areas (simulated, not compiled). `MV_NAV_CLUTTER=0` turns it off.

Players see and touch nothing of it: every closed cell is a `func_nav_markup` box (`navProperty_NavGen NONAV`, `toolsnavattribute` faces),
the same kind of entity the map already had 278 of. It is read by the nav generator only.

1. After generating the map, on the plan alone (2 minutes, no CS2):
   `python check_play.py ../out/addon/maps/mg_monsoon.vmap --only 9 --json <own file>`
   It must say `clean`, `0 stations off the nav` and a route from both bases to every flag. (Before generating: add `--nav-plan`.)
2. Make a scratch addon, never the real one: the nav preset writes an unlit .vpk in the place of the lit one.
   Copy `mg_monsoon.vmap` into `content/csgo_addons/mv_navtest/maps/`, plus the compiled models and materials it needs
   (junction or copy `game/csgo_addons/mg_monsoon/models` and `materials` to `game/csgo_addons/mv_navtest/`), then under the watchdog:
   `python C:\source1\cs2mapping\tools\rcompile.py map <content>\csgo_addons\mv_navtest\maps\mg_monsoon.vmap --preset nav --log <log>`
   (expect 1 to 2 hours if it runs to the end).
3. The area count is on the last `NAVGEN` line, `stage 01 / 01: IslandRemoval`, before the slow passes. For the count alone, stop there.
4. For links and flags let it finish, then `python tools/navcheck.py <game>\csgo_addons\mv_navtest\maps\mg_monsoon.vpk --lobby`.
5. Bad (a flag without a route, bots standing still at cover): `MV_NAV_CLUTTER=0`, generate again, and take the cells near that place out of
   the json. After props have moved a lot, make the list again (scripts named in section 4 of the nav report) and repeat step 1.
