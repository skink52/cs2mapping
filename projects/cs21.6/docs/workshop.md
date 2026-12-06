# Workshop page art

AI-generated (Claude) for skink52. Page rules (sizes, under 1 MB, no other game's logos): [docs/creation/workshop.md](../../../docs/creation/workshop.md).

Per map: `out/workshop/<map>/preview_icon.jpg` (1024x1024) and `gallery_<n>_<shot>.jpg` (1920x1080), all under 1 MB. They are
renders of the converted 1.6 maps, so they stay out of git like the maps. Text on them is only "COUNTER-STRIKE 1.6" and the map's
1.6 name, as on the loading screens.

## Making them

From `projects/cs21.6`, after `build_all.sh` has written `out/<map>/addon` (PC: put `build/shim` first on PATH for `python3`):

```sh
python3 preview/scene.py out/dust2/addon/maps/cs16_dust2.vmap out/dust2/addon preview/ws_dust2   # ws_render.sh does this if missing
sh preview/ws_render.sh dust2 1920 1080 2          # gallery + icon shots, 2x supersampled -> build/ws/dust2_*.png
python3 preview/ws_compose.py dust2                # grade, vignette, title, captions -> out/workshop/dust2/
```

About 40 s a map on the PC (headless Edge, SwiftShader); run all three under the watchdog.

| File | Job |
|---|---|
| `preview/workshop_shots.json` | Shot specs per map (`from`/`at` points, height over the floor or `from_z`/`at_z`, `probe` to stand under a roof), which shot is the icon, gallery captions. |
| `preview/ws_cams.py` | Specs to cameras: stands each camera on the floor below `probe`, aims it at the target. Warns when no floor is found. |
| `preview/ws_view.html` | Renderer: `view.html` plus a 4096 sun shadow map, sky/ground ambient, haze, ACES tone map, softened sky. `shadow=0` for indoor shots (no lights here), `nosky=1` + `bg` for the aerial view. |
| `preview/ws_shot.py` | Renders shots supersampled and downscales (Lanczos). `WS_TIMEOUT` seconds a shot (default 300). |
| `preview/ws_compose.py` | Colour grade, light sharpening, vignette, bottom shade, title block on the icon and first gallery shot, captions; JPEG quality lowered until under 1 MB. |
| `preview/ws_render.sh`, `preview/ws_sheet.py` | One map's gallery and icon renders (small sizes: gallery only, for trying cameras); a contact sheet of them. |

Placing cameras: a top-down render (`pitch 89.99`, narrow fov from high up, `nosky`) with a 512-unit grid drawn over it gives the
coordinates; `ws_cams.py` with a grid of points prints floor heights. A camera outside the playable space shows mirrored signs
(it sees the back of a face). Indoor sites (nuke A/B, train B) need `probe` under the roof and `shadow: 0`.

Shots (6 Dec 2026): dust2 icon Long A; train icon the yard; nuke icon the yard from the east rocks.
