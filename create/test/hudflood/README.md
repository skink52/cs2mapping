# hudflood: how much HUD does CS2 take?

> AI-generated code (Claude) for skink52. Used on 27 Dec 2026 to measure the limits in [hud.md](../../../docs/creation/hud.md); for a CS2 update that may have changed them, or for Linux.

A test map with one room and 33 `custom_hud_layout` entities (`make_addon.py`), a script that fills them until something breaks (`flood.js`, its head says what each mode does), and a runner (`server_flood.py`): a dedicated server
of your own without plugins, one hidden client that joins it, a server and a client for every mode, pictures of what the client shows, everything put back afterwards.

- `python create/test/hudflood/server_flood.py status`, then `go many8,many` (all layouts together, about 11 minutes) or `go text,burst,burstcls,on,off,join,ever` (one layout, about 25 minutes). Results: `work/results_server.txt`.
- **Needs** (paths by environment variable): `SF_SERVER` the dedicated server, `SF_GAME` CS2 with Workshop Tools, the same version; `SF_K4` a folder with `k4game.py`, `desk.py` and `vpk_add.py`, which start a hidden client with its own settings and write
  files into a `.vpk`. **Those three are not in this repository**, so on another PC `flood.js` and `make_addon.py` serve, and a person joins the server by hand.
- The run on 27 Dec used the same three files from another folder; this copy only had its paths changed and was not run again.
