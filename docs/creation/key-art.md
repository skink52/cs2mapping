# Key art: loading screens and Workshop pictures rendered from the real map

How to make cover art from a map's own geometry, props and models in Blender, instead of drawn or generated pictures. Worked out on Skylark
(24 Dec 2026): five loading slides, a square thumbnail and a gallery picture, all in Blender 5.2 (Cycles) on an Intel Arc B580. Skylark's scripts
are local to that project, so the parts needed to repeat it are written out here. Checked: pictures looked at full size, slides compiled without errors.
Not yet seen on CS2's loading screen.

Why it is worth it: skink52 turned down the drawn art as "silly and ai generated". A render of the real place, with the real models, also tells
players what the map is. The time goes into the scene once; after that a new picture is a few lines and 2 to 4 minutes of GPU time.

## The steps

| | Step | Time on this PC |
|---|---|---|
| 1 | [Read the `.vmap`](#1-read-the-map) into arrays: meshes, props, lights | a minute or so |
| 2 | [Export props and stock materials](#2-export-props-and-materials) with Source 2 Viewer's command line | minutes |
| 3 | [Build one base `.blend`](#3-build-the-base-scene) and keep it | minutes |
| 4 | [Write a shot](#4-compose-a-shot): subject, camera, light, effects | a few lines each |
| 5 | [Draft at half size](#5-draft-then-final), look, fix, repeat; then the final | draft 7 to 14 s of rendering, final 60 to 180 s |
| 6 | [Title, sizes, install, compile](#6-title-and-install) | seconds |

Rebuild steps 1 to 3 only when the map changes.

## 1. Read the map

`tools/vmapedit.py` loads the `.vmap` (`VE.Map(path)`), and `tools/mapsanity.py`'s `_streams` decodes the mesh data. Walk the node tree from `m.world`:

- **`CMapMesh`**: walk each face's half-edge loop (`faceEdgeIndices`, `edgeNextIndices`, `edgeVertexIndices`). Take positions from `vertexData`, material from
  `faceData` `materialindex`, and UV, normal and paint tint from `faceVertexData`. World position = `(pos * scales) @ R.T + origin`. Blender's V is `1 - v`.
  Group faces by material: one Blender object per material.
- **Skip** tool materials (`tools/...`), triggers and `func_nav_markup`.
- **`prop_static` / `prop_dynamic`**: model, origin, angles, scales, `modelscale`, `rendercolor`.
- **`light_*`**: class, origin, angles, `brightness_lumens`, `color`, `size_params`.

Save as `mesh.npz` plus `scene.json`, so Blender never has to parse the map.

## 2. Export props and materials

```
Source2Viewer-CLI -i <pak01_dir.vpk or file.vmdl_c> -o props -f <model paths, comma separated> -e vmdl_c --gltf_export_format glb --gltf_export_materials --gltf_textures_adapt --game <CS2>\game\csgo
Source2Viewer-CLI -i <pak01_dir.vpk> -o mats -f <vmat_c paths> -d
```

Your own compiled models work the same way with the `.vmdl_c` as `-i`. If you still have a model's high-resolution source (the `.glb` it was made from), use that
for anything that will fill the frame; the game version is for the background.

## 3. Build the base scene

**Units and axes.** 1 Blender unit = 100 game units, axes unchanged (z up). Shot scripts take game units, so positions can be copied from Hammer or the map digest.

| Thing | Conversion |
|---|---|
| Source angles (pitch, yaw, roll) | `Rz(yaw) @ Ry(pitch) @ Rx(roll)` |
| S2V `.glb` prop | metres to game units: x `1 / 0.0254`; then turned 90° about z. Check each against the known bounds in `data/stock_prop_facts.jsonl` |
| `light_rect` | Blender area light; its local -Z must point along Source +X. Colour: `(c / 255) ** 2.2` |
| Light power | watts = lumens x 0.02 at this scale, then judged by eye and metered |
| `rendercolor` | object colour, multiplied into every prop material's base colour |

- **Instance the props** (one mesh, many objects). Never duplicate meshes.
- **Paint must be opaque.** Set alpha 1 and transmission 0 on every hero material that isn't glass.
- **Window and sky backdrops**: check what the camera sees through each window. A painted backdrop that crossed a window here turned out to be wrong in the map too.

### Memory

The full scene took 18 GB at first; it ended at about 7.5 GB. What did it, in order of effect:

1. **Textures as files, never packed.** Cycles' texture cache only works on image files: `scene.render.use_texture_cache = use_auto_generate_texture_cache = True`.
   A `.glb` import packs its images, so write them out and point the images at the files. Free Blender's own copy (`image.buffers_free()`) before rendering.
2. **Cap texture sizes**: 2048 for map and props, 4096 for the hero models.
3. **Cull** props that are outside the camera's view and farther than about 2,500 units (`hide_render`). Keep the near ones: they cast shadows and show in reflections.

## 4. Compose a shot

Each shot is one function: place the subject, add effects, set the camera, light it.

- **Make the subject big.** The first drafts all failed the same way: beautiful scenery and tiny subjects. The hero should span a quarter to a half of the frame's width
  (a 500-unit model about 900 units from a 24 to 33 mm lens). A second, smaller subject farther away gives depth and a story.
- **One idea per picture, in one landmark** people will recognise from the map. Stand where a player could stand.
- **Nothing important behind something else.** Check that the second subject and the effects aren't hidden by the first.
- **Lens and focus**: 22 to 33 mm. Focus on the hero, with `aperture_fstop` 0.5 to 0.8 at this scale (1 unit = 100 game units), which blurs the background a little.
  Small-scale scenes gain a lot from it; strong blur hides the map.
- **Leave room for text**: CS2 covers the right-hand side of the slide ([safe area](hud.md#loading-screens)), and the title sits at the lower left.
  Put the hero in the middle or right of centre, but not in the last 300 px.
- **Look for intersections**: a model through a roof or a post is obvious in a still. Turn or move the subject.
- **Hide clutter** that reads badly in a still, such as loose papers on a floor.

### Light

- Start from the map's own lights, scaled up a little (x 1.2; windows x 2.2).
- Add one very large soft area light under the ceiling, and a weaker one from the camera's side.
- Add a **rim light** for the hero: behind it as seen from the camera, high, to one side, slightly blue, invisible to the camera. This is what separates it from the background.
  Pale models need about a third of the power.
- Emissive surfaces (window panes, tubes) need their emission raised to look lit.

### Effects

Real geometry and volumes, not pasted pictures:

- Smoke trails, vapour and explosions: density written with numpy into OpenVDB files, rendered as volumes, cached on disk. Needs `volume_bounces` 4 or the smoke goes grey.
- Engine flames: an emissive volume cone with a falloff along its length, plus a small warm light.
- Cotton or cloth: scattered clumps of `Curves` hair over a volume core. About 700 clumps looked as good as 1,900 and rendered faster.

## 5. Draft, then final

| | Draft | Final |
|---|---|---|
| Size | 960x540 | 1920x1080 (1080x1080 for the square) |
| Samples | 48 | 224 |
| Adaptive threshold | 0.05 | 0.01 |

Both: OpenImageDenoise, 8 bounces, `sample_clamp_indirect` 8, caustics off, view transform **AgX - Medium High Contrast**, 16-bit PNG.

- **Exposure is metered, not guessed.** Save the render as a linear EXR, take the log-average brightness (between the 5th and 97th percentile), and aim for 0.19;
  hold the brightest 1 % below 9. `ev = min(log2(0.19 / average), log2(9 / p99))`. Then save the same render through AgX with that exposure: no second render.
- **Set it by hand for a dark foreground.** Under a roof, the meter overexposes the view outside. There, use about 0.7 to 1 stop less than metered.
- **Finishing**, kept light: bloom from the brightest parts only, a small vignette, fine grain, a slight contrast curve.
- **Judge at full size**, and put drafts side by side on a contact sheet. Fix composition in drafts; finals only sharpen what is already there.

### Sharing the PC

Run one Blender job at a time, `blender -b base.blend --factory-startup --python-exit-code 1 --python shot.py -- <args>`, below normal priority, under
`autoport/watchdog.py` and `autoport/memgate.py`. The queue script also waits for 10 GB of free memory, stops itself under 3 GB, and gives way to `vrad3.exe` and to CS2
unless skink52 says otherwise. One or two pictures per job, so a stopped job loses little. On Arc the Cycles device type is `ONEAPI`.
With `--factory-startup` the GPU must be switched on in the script: set `compute_device_type`, call `get_devices()`, then enable the devices.

## 6. Title and install

- **Use the HUD's own font.** CS2's is Stratum2. For a picture, export it from your own install (Source 2 Viewer opens the game's font files) and draw with PIL.
  It is a commercial font: keep the file out of the addon and out of git; only the finished picture ships.
- **Lettering**: main line in Bold capitals at 128 px on a 1080p slide, letter spacing 3.5 % of the size. Second line at 40 % of that size, spaced out to the same width,
  in the HUD's accent colour. Behind both: a soft dark glow, no boxes or bevels.
- **Controls panel** (on about half of the slides, left side): the HUD's keycaps and labels on a soft dark plate. Take the wording from the in-game help, so the two agree.
- **Keep text inside** x 252 to 1348, y 104 to 948.
- **Thumbnail**: its own square camera, not a crop of a slide. 1024x1024 JPEG under 1 MB, larger title, centred.
- **Slides**: `<map>_png.png`, `<map>_1_png.png` ... each with its `.vtex`, in `panorama/images/map_icons/screenshots/1080p`
  ([naming](../porting/pipeline.md#loading-screen-background-images)). CS2 starts at a random slide, so put the title on all of them.
  Compile only these: `resourcecompiler -i <file.vtex> -f -nop4`, from CS2's `game\bin\win64`.
- **Keep the finished pictures in the project** and have the deploy script copy them. Otherwise the next deploy writes the old art back.
- Back up the old art first, and show skink52 the set before replacing it.
- Credit the models' authors in the Workshop text, as for the map itself.

## Mistakes to skip

| What happened | Instead |
|---|---|
| A pass of prop upgrades was started for close-ups, then cancelled | The map's props were good enough once the hero was large and the background slightly soft |
| All shots drafted with small subjects | Set the hero's size first, then find the background |
| Metered exposure under a roof washed out the scenery | Fix the exposure by hand for that shot |
| Packed textures: the cache did nothing, 8.8 GB | Image files on disk |
| The render's running-time limit counted the wait for memory | Wait for memory outside the watchdog |
| A still showed posts that stop short of the ground | Look at finals for map faults too, and list them for the map |
| One scene made Windows reset the graphics card three times (`DEVICE_LOST`, event 141 in the Application log), even at a quarter of the size. The cause is unknown | Smaller blocks for the card (`CYCLES_CONCURRENT_STATES_FACTOR=0.25`, set before the first render). If a scene still resets it, render that one on the processor at idle priority: 28 minutes for a 1080p final |
| Cloth, skin, hulls and rifles shone like wax | The map's wetness lowers roughness everywhere. Give the heroes a floor: 0.85 to 0.95 for cloth, dull paint on hulls |
| A strong fill light bleached a face and a rifle | Fill lights cast no mirror image; tie a lamp to one hero, then check the draft again, because its spill may have been lighting the scene |
| White sky | Darken the sky for the camera only, so the light on the scene stays |
| Haze dimmed everything alike | Start it behind the subject and let it rise fast |
| Things on a table or crate floated | Compute a resting place for each piece, on the boards and not on the battens; measure the gap of anything that leans |
| A rotor vanished against trees, or stood still | Short shutter: soft tips, readable blades |
| Simplifying a material per object took 5 GB more | It breaks the sharing of copies. Leave the shared materials alone |
| Bare, clean crates looked like placeholders | Lettering of our own, scratches, dirt in the joints, wet patches, a few leaves |
