# Publishing to the Steam Workshop

Engine/platform facts (game folder is what uploads, renamed-map leftovers, `host_workshop_map`, "removed" text on fetched pages):
[cs2-gotchas, HUD/loading/Workshop](../reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop). This page is the publishing workflow.

## Upload

Step by step for one map:

1. `python tools/release.py <content addon>/maps/<map>.vmap [--name NEWADDON]` plans a clean addon with only the files the map uses and
   prints PUBLISH.md (dry run: it writes nothing). Add `--apply` to copy it into content and game `csgo_addons/<name>`.
2. Follow PUBLISH.md's "Before you upload" step: `mat_print_error_materials`, then `map_workshop` without `-tools`.
3. Upload with the Workshop Manager (Workshop Tools launcher), as PUBLISH.md lists. release.py never uploads.

- The Workshop item is the compiled **game** folder (`game\csgo_addons\<addon>`). The build copies README, licence and CREDITS files into `out/game` (and
  `out/addon`) so they ship (Hellmatch's `build_all.sh` last lines; [`create/build/build_all.example.sh`](../../create/build/build_all.example.sh)).
- Game mode **Custom**. The mapper manages titles and descriptions.
- Before uploading a **renamed** map, delete the old name's files from content and game.
- Ports: credit the original mapper in the loading screen text and description ([../porting/conventions.md](../porting/conventions.md)).
- **Visibility:** the Workshop tools can't upload an item as unlisted; an update of an unlisted map came out public (27 Dec 2026). Set it back on the item's page (Change Visibility) after every upload, then look without a login.

## Download size

What a player downloads is the game folder. Measured on three 64-player maps of 1.6 to 2.1 GB (30 Dec 2026): two thirds textures, then the map `.vpk` (baked props, physics, light), then the 3D skybox (90 to 110 MB).

1. **Textures** (`create/texture_shrink.py`): 2048 -> 1024 takes 75 % off a file. Halve normal, roughness and AO of props, guns and soldiers first: nothing to see in renders at arm's length. Then the colours of scenery and soldiers: slightly
   softer up close. Leave ground, first-person arms, gun colours, signs with text, and everything that has under 5 texels per world unit now (tanks, aircraft, bunkers in one atlas): halving those shows.
   Models, UVs, baked light and the map stay as they are; only the materials compile (150 of them: 2 minutes). `csgo_weapon` and `csgo_complex` with metalness or alpha pick BC7 themselves: a smaller format is not on offer.
2. **3D skybox** (`create/sky_lods.py`): the skybox carries every LOD of every prop. Leaving out the ones nobody can see: 110 -> 57 MB and 91 -> 66 MB. The skybox map needs a compile of its own (6 to 12 minutes).
   A bake outside Hammer leaves `_vrad3` (380 MB) in the game folder, and the Workshop tools would upload it: move it away first.
3. **Unused files:** a project's `prune_game.py` (mg_trenchwarfare) lists compiled files nothing asks for.

The build puts full-size pictures back unless the step is part of the deploy (the three maps' deploy tools run it, with the list in `data/textures_1024.txt`).

## Page assets

- Images under 1 MB each: preview icon 1024² (or 1080²), gallery 1920×1080, added after publishing via the item page's "Add/edit images & videos".
  A GIF can't be the thumbnail; use PNG/JPG. `python3 create/loading.py workshop <in.png> <out.jpg> [WxH]` shades the top/bottom lightly and saves a JPEG
  under 1 MB (lowering quality until it fits).
- Video: only YouTube links (upload there first).
- **Screenshots before in-game captures exist** (Space Racer): software renders of the real models with the real HUD laid over them (`create/smd_view.py` +
  the HUD pictures from `create/hud_check.py`), labelled as renders that captures can replace. Icon drawn at 256 px in the palette and scaled ×4
  nearest-neighbour (~35 KB).
- Keep a `workshop/README.md` in the repo: file → purpose, upload steps, title and tags.

## Description

- Steam BBCode, 8,000-character limit (Space Racer used ~6,400). Keep it in the repo (`docs/WORKSHOP_DESCRIPTION.txt` or `workshop/description_bbcode.txt`).
- Every map gets one in its content addon folder, `<addon> STEAM DESCRIPTION.txt` (skink52, 2 Nov 2026). Ports get it from autoport's last step.
- For script-run games add a **Server requirements** block (Hellmatch): map name and `host_workshop_map <id>`, game type Custom; the cvars the map sets
  and the `APPLY_CVARS` opt-out; plugin types that break it (AFK managers, no-respawn, spawn protection, TK punishment, anything blocking scripted damage);
  measured server load and how to check it (the once-a-minute "script time" console line); bots.
- How it was made (AI-written code directed by skink52), credits, licence text, "Not affiliated with or endorsed by …".
- Keep `docs/WORKSHOP_CHANGELOG.md` with each update's notes **exactly as posted** ([template](templates/WORKSHOP_CHANGELOG.md)).

## Keeping it safe to publish (IP)

Practical rules used for every original addon (not legal advice); checklist template: [templates/WORKSHOP_COMPLIANCE.md](templates/WORKSHOP_COMPLIANCE.md).
- No other game's names, logos, characters, screenshots or ripped assets in the title, tags, images or the addon. Genre mechanics (grid bombs, anti-grav racing,
  laps, boost pads) belong to nobody; expression (names, characters, art, music) does.
- Everything shipped is original (generated) or CS2 stock, or under a licence that allows it, with credits (`CREDITS.md` in the addon root, licence text in
  the description; [template](templates/CREDITS.md)).
- Say "Not affiliated with or endorsed by …" for any game the rules are inspired by. Under BSD-style licences don't use the upstream project's name to endorse
  (Hellmatch replaced Freedoom's logo art and renamed away from "FreeDM").
- Fan-ripped models (e.g. a weapon mesh named "BF1 All weapons") are a DMCA risk: replace them with CC-licensed or generated ones before publishing.
- Synthesised sound and music avoid copyright claims on YouTube trailers too.

## Licence

Standard for every skink52 repo (from 30 Oct 2026): free for non-commercial use, no selling or paid products/services.
- `LICENSE`: short header (what's covered, extra permission, what's excluded) + PolyForm Noncommercial 1.0.0 full text (code, scripts, tools, docs).
  Keep the `Required Notice: Copyright (c) 2026 skink52 (https://github.com/skink52)` line.
- `LICENSE-CC-BY-NC-4.0.txt`: full CC BY-NC 4.0 text (art, models, textures, sounds, music, maps). Attribution "<project> by skink52".
- Extra permission in the header: game-server use is allowed, including donation/VIP servers, as long as the work itself isn't sold or paywalled.
- Third-party parts keep their own licence and are listed as "Not covered" (Freedoom BSD in Hellmatch, vendored MIT code, CC BY models, Valve files).
  Don't relicense GPL-derived code as non-commercial (GPL forbids extra restrictions); keep it GPL or reimplement it.
- Build scripts copy both licence files into the addon (`out/game`) next to CREDITS.
- Earlier MIT / CC BY releases stay under those terms; only new versions change. Contributors' code needs their OK before relicensing
  (ideas reimplemented from Ninja-Chris's cs2-slop-porting are fresh code, so fine).

Examples: the bomb-arena game (original tilesets and chibi T/CT characters instead of GPL BomberClone art, title without "Bomberman"),
Space Racer (`docs/WORKSHOP_COMPLIANCE.md` in its repo), mg_deku_tree (no ROM assets, no fan models of the game's characters).

## Promotional material

Hellmatch's trailer pipeline (Python + ffmpeg): synthesised music, fire/ember effects, screen-melt transitions, text in the game's HUD font, GIF export with
palette generation (`gifsicle` to shrink). Keep logos of other projects out of every frame.
