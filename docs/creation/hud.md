# HUDs, screen overlays, loading screens and radar

## The custom HUD (`custom_hud_layout`)

CS2 maps can add their own HUD with no plugins: a `custom_hud_layout` entity points at a Panorama layout, and the map's cs_script switches CSS
classes and text on its panels, for everyone or per player.

**Files** (in the addon's content folder; they compile with the map, or with `resourcecompiler -f -i <file>`):

```
panorama/layout/custom_game/<name>.xml      -> the entity's layout keyvalue: in Hammer pick the .vxml; the entity stores the source name (`.xml`). A plugin spawning one must pass the `.xml` name (a `.vxml` name is refused by the client: cs2-gotchas)
panorama/styles/custom_game/<name>.css
panorama/images/custom_game/<name>/*.png    -> url("file://{images}/custom_game/<name>/x.png") in the css
```

**Minimal layout** (the shape used for every env_screenoverlay replacement):

```xml
<root>
	<styles>
		<include src="file://{resources}/styles/custom_game/mymap_overlays.css" />
	</styles>
	<Panel class="Root" hittest="false">
		<Panel id="IntroOverlay" class="ScreenOverlay Hidden" hittest="false" />
	</Panel>
</root>
```

```css
.Root { width: 100%; height: 100%; }
.ScreenOverlay { width: 100%; height: 100%; background-size: 100% 100%; background-repeat: no-repeat; opacity: 0.8;
                 transition-property: opacity; transition-duration: 0.1s; }
.ScreenOverlay.Hidden { opacity: 0; }
#IntroOverlay { background-image: url("file://{images}/custom_game/mymap/intro.png"); }
```

```js
// maps/scripts/overlays.js on a point_script; map I/O: RunScriptInput Show_IntroOverlay / Hide_IntroOverlay
import { Instance, CustomHudLayout } from "cs_script/point_script";
const layout = () => { const e = Instance.FindEntityByName("mymap_overlay_layout"); return e instanceof CustomHudLayout ? e : undefined; };
for (const id of ["IntroOverlay"]) {
    Instance.OnScriptInput(`Show_${id}`, () => layout()?.SetHasClass(id, "Hidden", false));
    Instance.OnScriptInput(`Hide_${id}`, () => layout()?.SetHasClass(id, "Hidden", true));
}
```

Working examples: `ports/mg_mario_party/panorama/` + `scripts/overlays.js` (20 game-select overlays), and the mg_swag_multigames port (17 overlays,
including a "tunnel vision" black screen with a hole). The CS:GO overlay textures are decoded from VTF to PNG; the panel's opacity stands in for the
material's `$alpha`.

### Script API

`SetHasClass(panelId, cls, on)` (everyone), `SetHasClassForPlayer(slot, panelId, cls, on)`, `SetDialogVariableString` / `SetDialogVariableStringForPlayer` for text
(`{s:name}` in a Label), `Reset()` / `ResetForPlayer(slot)`, `SetInputCaptureEnabled(slot, on)` + `Instance.OnCustomHudClicked` for clickable buttons.
Patterns (send only changes, reset on activate/team change, per-tick budgets): [../reference/cs_script-notes.md](../reference/cs_script-notes.md#hud-custom_hud_layout).
A send-only-changes cache never repeats a hide, so one lost hide leaves a panel up for good (trench warfare's orders sheet, 13 Dec 2026).
Add a failsafe that hides past the cache whatever the game state rules out (deployed, dead, not flying, a timer long past), and every
few seconds re-sends the hide of each panel the cache has hidden: `projects/trenchwarfare-cs2/src/modules/40_hud.js` `hudGuard`,
[docs/HUD.md "Failsafe"](../../projects/trenchwarfare-cs2/docs/HUD.md#failsafe-nothing-stays-on-screen-13-dec-2026).
Panel types, scoreboard classes and other engine-side limits: [cs2-gotchas, HUD](../reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop).

### `observable`: a watched player's HUD

`observable 1` shows whoever watches a player (dead, spectator, no side yet) that player's version of the layout. When he stops watching, whatever the watched player had on and he himself
has no value for stays on his screen until he joins again (seen on mg_monsoon with two players, 26 Dec 2026; the cause is read from client.dll; [gotchas](../reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop)).

- **New map:** leave `observable` at 0 unless watchers need that HUD. A script that draws its own spectator screen (the racers, IRONFRAME) does not need it.
- **A map that is out already, or one that needs 1:** `create/hudguard.js`, no map compile. The class `HudGuard` gives each class that makes a panel visible a value for everybody, alternating between
  "off" and "not set" (they look the same), so that every client looks it up again; and it clears the letters, bars and colours of the watched player for the one who stopped watching. The file's head shows the call.
  Used by the racers, Hellmatch, Hellmatch ZE, CS 1.6, IRONFRAME and Nanite Temple. A script that writes true or false for every class to every player anyway (TTT) does not need it.
- **Test:** `node create/test/hudstuck.mjs` runs any mock engine with clients who watch each other and says what stays on whose screen. A project's runs are in its `test/hudstuck.json`.

Status: simulated against a client written after the files; the cure is not seen in the game yet.

### How much fits: 98,304 bytes for all players on one layout, about 480 KB for all layouts

CS2 packs a `custom_hud_layout` with everything it holds for every player into one buffer of **98,304 bytes**; past that the server crashes ([gotchas](../reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop)).
Measured on 27 Dec 2026 with a dedicated Windows server and a real client (Linux not measured; the kit is described below):

| What | Holds | Breaks |
|---|---|---|
| texts in one layout, in small steps, in one tick or while somebody joins | 94,000 letters (90,000 in one tick) | 96,000 |
| (player, panel, class) entries in one layout, on or **off again** | 23,200 | 24,000: about 4 bytes each |
| all layouts together, then somebody joins | 480 KB in 8 | at 960 KB in 16 his HUD stayed empty, at 1,920 KB in 32 he was thrown out (`NETWORK_DISCONNECT_DELTAENTMSG_OVERFLOW`); the server lives on |

- **An entry counts for ever.** Switching a class off, `ResetForPlayer`, a round restart, the player's leaving: nothing gives it back before the map changes. A text counts with the letters it has now, an emptied one next to nothing.
- So count **what ever was**, not what is on. A script that counts what is on sees 8 KB and has 60. **Aim: under 60 KB a layout and 400 KB in all layouts together, after three hours with 64 players who come and go.**
- The limit is one entity's: more copies of the layout help against the first number, and do nothing for the second.
- A client shows nothing of a label whose text is long: 160 letters were there, 240 were not (22 px type, one line).

What brings a HUD down, in this order:

1. **What is the same for everybody goes out once** (`SetHasClass`, `SetDialogVariableString`), and only what differs is sent to a player. TTT's scoreboard and the innocents' HUD: 170 KB -> 13 KB on one entity.
   Give the exceptions first, in the same tick, and keep room for them: an exception that is refused leaves the shared text standing, so the shared text must never be a lie that matters (no "You are INNOCENT" for everybody).
   With copies of the layout a shared value stands on **every** copy, and every client draws all of them: each top panel needs a class that shows it, given to each player as a value of his own on his own copy, last, when the
   rest is out. One forgotten panel is there 16 times (TTT's scoreboard lay outside the panel that carried the switch; a test that merges the copies did not see it).
2. **What is not shown holds no text**; "off" is not sent for a class the player never had.
3. **A count and a limit** (`create/hudpack.js`, class `HudPack`): pictures and descriptions stop first, a menu whose lines do not fit does not open.
4. **Copies of the layout in the map** (`create/hud_copies.py`, an entities-only compile), the players shared out over them; a script cannot make them itself.

Count **every** sender: `create/hudguard.js` sends entries for people who watch others, 7 KB nobody had counted in one test (give the guard wrapped layouts that count, projects/cs21.6 `guardEnt`).
Measure with `node create/test/hudsize.mjs` (any mock engine; it counts itself; its head has the options). "ever" is what CS2 packs, "all together" what a joining player
gets; `rows=600` shows how both grow. "now" is only what is on: the older budgets count it.

- **Letters as classes are the expensive kind**: a cell that has shown 30 different letters holds 30 entries for good. A `Label` with a dialog variable costs its letters once. Where the look needs pictures, make whole lines one picture.
- The three crashes of November 2026 (12 and 14 people in Space Racer, 5 on IRONFRAME) were this: by "ever" those builds pass 98,304 bytes in minutes; what was on was 18 to 41 KB. The 16 KB written in older notes was a wrong guess.
- **Measure CS2 itself again** (after an update, or on Linux): `create/test/hudflood/` (its README says how). It floods one layout, or 32, on a server of its own, and says what held.

### 64 players

Every map with a HUD has to hold 64 connected players with **nothing left out** (skink52, 27 Dec 2026). The limits above are the net under that, not the way to do it.

Simulated with 64 players, names of 31 letters, coming and going (`hudsize.mjs`; "ever" at 4.1 bytes an entry, 27 Dec 2026). Limits: 98 KB a layout, about 480 KB for all.

| Map | Copies | Players on one | Panels a client builds | Fullest copy, ever, after 1 h / 3 h | All copies together, 1 h / 3 h |
|---|---|---|---|---|---|
| CS 1.6 0.2.1 | 32 | 2 | 4,400 | 5 / 7 KB | 130 / 145 KB |
| TTT 1.2.4 | 16 | 4 | 5,200 | 8 / 9 KB | 122 / 129 KB |
| Hellmatch 0.2.7 | 8 | 8 | 2,800 | 45 KB / not run | 346 KB / not run |
| Hellmatch ZE 0.2.5 | 8 | 8 | 3,000 | 54 KB / not run | 431 KB / not run: past the aim, change the map within about an hour and a half on a full server |
| Racers 0.8.3 | 12 | 6 | 3,800 | 38 / 39 KB (Neon 35 / 38) | 402 / 424 KB (Neon 376 / 408) |
| Monsoon mv-2.11 | 32 | 2 | 12,100 | 12 / 13 KB | 272 / 304 KB |
| Trench warfare | 32 | 2 | 3,650 | 8.6 KB after 1 h (counted at 5 bytes); the Workshop's build with 12 copies 47 KB | not counted; the Workshop's build 448 KB |

Builds with one layout do not hold a full server: the racers up to 0.7.4 pass 98 KB in 5 to 10 minutes (Space Racer with 12 people too), TTT before 1.2 in the first round.

- **A slot keeps its copy** (`slot % copies`), also for whoever comes after him: what a slot was sent stays, so a copy never pays for more than its share. "The emptiest copy" fills all of them in an hour of coming and going.
- **`observable 0`** on every copy (`create/hud_copies.py --observable 0`): with 1 the guard's entries for watchers land on the copies of all they watched, and fill them.
- **What belongs together goes out whole or not at all** (`HudPack.book`): a box and its text, a menu with all its lines. **Nothing takes the player's control or money before its picture is there**: the cursor, the freeze and the
  sale come after the last line. TTT's shop once held a player in front of nothing and took his credits.
- **A default must not look real**: "INNOCENT" or "Karma 1000" for everybody is what a player reads when his own value had no room. Leave it empty.
- **A mark or needle with many steps: two classes, one rule.** A class a step (`x0..x191`) leaves an entry for every step a player ever passed: 1,400 for one man in 20 minutes at a map with 12 marks. Give the step as a coarse and a fine
  class (`xh8 xl4`) and write the css for the pair (`.Mark.xh8.xl4 { transform: ... }`): 28 entries an axis at most, the same place on the screen, no extra panel (Trench warfare: `hStep` in `40_hud.js`, `step_sel` in `tools/tw_hud.py`; 16.5 KB became 8.6). Simulated.
- **A budget of changes a tick needs a memory that knows what went out.** Remember a row as drawn only when every change of it was sent, and forget *first* when a part is emptied: the emptying can be cut short too. Space Racer up to 0.8.0 reset what its
  rows were drawn from only after a complete emptying; when the race HUD came back a tick later, watchers had no lap, field size or team score until the text changed (150 s in the test). Nothing was "refused", so the byte count saw nothing.
  `create/test/hudcut.mjs` plays the same game with and without the budget and compares what is on each screen; `hud64.mjs` runs it where `test/hud64.json` names the budget (`"cut": "HUD_BUDGET"`).
- **Who is drawn first must change.** When a tick's budget runs out, the next tick starts with the first who was left short. Always from the top of the same list, the last ones of 64 had no HUD for up to 75 s (Hellmatch, Hellescape until 27 Dec 2026).
- **Capitals can be longer**: one ß becomes two S. Make a name large first, then cut it. And never cut through a surrogate pair.
- **Names are bytes**: a Cyrillic letter is two, a Chinese one three. Cut names that go to everybody by bytes (TTT `cutBytes`, 40 on the scoreboard).
- **Test:** `node create/test/hud64.mjs projects/<project> seconds=3600`; the project's `test/hud64.json` says how to run it. It runs with Latin, Cyrillic and Chinese names, and with `xml` and `css` in the json it
  also works out what ONE client draws, all copies on top of each other (`create/test/hudclient.mjs`): his own copy and nothing of the others. Then the map: an entities-only compile, unless its `.vmap` has edits that are not built yet.
- **A copy that serves somebody else must cost nothing.** Every client holds all copies. The racers' first 22 (32,000 panels) took Space Racer from about 6 ms a frame to about 11 (CS2, 27 Dec 2026, one noisy look, not measured
  fairly yet); 32 copies of CS 1.6 and Monsoon cost nothing that showed. What the racers had and those have not: 31,700 panels laid out in copies nobody saw, and 200 endless animations running there. So:
  - out of the layout, not only transparent: `.MyRoot { visibility: collapse }`, `.MyRoot.stOn { visibility: visible }`, the same for each screen part. `opacity: 0` panels are still laid out;
  - an animation belongs to a state class (`.MyRoot.stLobby .Logo { animation-name: ... }`), never to the panel alone: then it can run only where a player has that state;
  - few panels: a static text is one picture, not a panel a letter; a text known ahead likewise; a text with a name or a number in it is a few cells, each a letter or a known piece of text (racers: 1,447 panels a copy became 320,
    and a player's classes became so few that 12 copies hold 64 players where 22 were needed).
  `hud64.mjs` checks it from the xml and css: at most 8,000 panels on a client, no animation in a copy without a player. In CS2: `D:/work/racerhud/hudcost.py` measures the frame time with all, half and one of the copies.

## Generating a game HUD

Original addons write the xml/css from Python. [`create/panorama.py`](../../create/panorama.py) holds the helpers (`Hud.rule`, `P`, `place`, `show_when`,
pixel-text rows, `char_line`, `preload`, `hide_with_scoreboard`, `write` with its asserts) and a worked example (`panorama.example('out/addon')`).
[`create/pixfont.py`](../../create/pixfont.py) is an original 8×8 pixel font; [`create/retro.py`](../../create/retro.py) the palette, dithering and ×k upscaling.

### Layout rules that survived CS2

- **No id on the top panel** (CS2 rejected Puppet Brawl's layout with "root panel with id"): wrap everything in an id-less panel.
- **State classes**: everything the script switches starts with `st` (`stOn`, `stLobby`, `stPick`…) and has **no rule of its own**, only in combination with a
  panel class (`.Card.stBrkFull`). Space Racer's HUD was thrown around the screen because the root's state class "Pick" matched the picker panel's class, so
  the whole root took that rule. `panorama.Hud.write(dynamic=…)` fails the build on a lone rule for a switched class.
- **Root hidden until a state is set:** `.MyRoot { visibility: collapse }`, `.MyRoot.stOn { visibility: visible }`, so a half-initialised HUD never flashes and a copy of the layout that serves another player costs nothing (see "64 players").
- **Static layout:** Panorama scales every screen to 1080 high. One fixed 1080-high screen panel; every panel a fixed size pinned from the top and from the left,
  centre or right edge; no vertical centring/bottom alignment, no `margin-bottom`, no fit-children boxes; negative margins only inside `flow-children: right`
  glyph rows.
- **Show/hide:** class-toggled `visibility: collapse` / `visible` for whole screens and boxes (Hellmatch uses it throughout: `.FdmRoot`/`.FdmRoot.On`, lobby mode, scoreboard hiding); `opacity` for what comes and goes all the time
  (it is not laid out again, but it is laid out: not for whole copies).
- Changing `horizontal-align` through a class doesn't move a panel; move things with `transform: translatex()/translatey()`, not class-driven margins.
- `@keyframes` names must be quoted. **An animation replays only when its name changes:** to re-trigger a "pop", alternate two identical keyframes
  (`pop` / `pop2`) (Space Racer `popFx`). Space Racer also uses `scale3d` keyframes, `animation-iteration-count: infinite`, `background-repeat: repeat`
  with `background-size: 6px 6px` (scanlines), `text-transform`/`letter-spacing` on Labels; whether CS2 accepts all of them is unconfirmed (the HUD
  works without the animation if not).
- **Lay out for 4:3 too** (1440 wide at 1080 high; many CS2 players run 4:3 stretched): panels pinned left, right and centre slide together as the screen narrows. IRONFRAME's garage (Nov 2026 playtest) had a right-pinned plate cover a centre-left one completely ("the section is blank") and an 880 px centre block over the right column. Give each column a fixed width so left + centre + right fit 1440, keep top-centre panels inside W/2 +- 280 (the kill feed starts at W - 430), and check with `hud_check.py --check-widths 1440,1920,2333`.
- Children are clipped to their parent (minimap dots in an 8 px parent vanished): make the parent as big as the travel, or `overflow: noclip`.
- Every display panel `hittest="false"`. Panel-id prefixes must not end in a digit (`x2` + "0" clashes with `x` + "20").
- Label font as CS2's HUD: `font-family: Stratum2, "Stratum2 Bold", Arial`.
- CS2 hosts custom HUDs in `<Panel class="WindowRoot"><CSGOCustomHud id="CustomHud" style="width:100%;height:100%;flow-children:none;">`; its own
  stylesheet doesn't style your class names. Hide your HUD while Tab is held with `.HUD_SCOREBOARD_VISIBLE .MyRoot.hidescores { visibility: collapse; }`
  (`hidescores` = a per-player opt-in class, Hellmatch `!hud scores`; `Hud.hide_with_scoreboard`).
- A layout that fails to compile is ignored silently: CS2 keeps the last good `.vxml` (Puppet Brawl ran a 3-day-old HUD), or shows no HUD at all when there
  never was one (Nanite Temple, 3 Nov 2026: `Hud.preload` named two loading-screen slides that didn't exist yet, the css failed with "Tried to register an
  empty resource weak-reference" and the xml with "Associate compile failed"; preload only images that exist). Compile it with
  `resourcecompiler.exe -f -i "…\panorama\layout\custom_game\<name>.xml"` (and the `.css`) and check for "1 compiled"; the porting build's asset pass (`build_maps.ps1`)
  compiles them since 30 Oct 2026; Hammer's own build doesn't. Changes need a full reload (`disconnect`, load again).

### CS2's own HUD zones (keep clear)

A custom HUD draws **above** CS2's kill feed and Tab scoreboard (cs2mapTTT, in-game verified 30 Oct 2026; see "The kill feed is drawn under
a custom HUD" below): an opaque panel there hides them. The other zones below (chat, health, ammo, team bar, radar) haven't been tested
either way: keep them clear, or hide CS2's HUD with the pawn input `SetHUDVisibility` (all or nothing;
[cs_script-notes](../reference/cs_script-notes.md#kills-rounds-and-score)). At 1080 high (as `create/hud_check.py` checks them):

| Zone | Area |
|---|---|
| Kill feed | x W−430 … W, y 72 … ~190 for 3 lines (~36 px per line) |
| Team counter / top bar | x W/2 ± 360, y 0 … 66 |
| Money / health row | y 1000 … 1080 |
| Chat | x 0 … 576 (hand-measured box x 18–571), y 600 … 1010 while typing; ~800 … 1010 when only the last lines show (lobby); 40% of the width on 4:3 |

### Text

- **CS2 caps a layout at 1024 panel ids: count them.** Every id the script names in `SetHasClass*` / `SetDialogVariable*` takes a place in a
  table of 1024 that never frees; past it the console says `The maximum number of panel ids has been reached, no more can be referenced` and
  those panels are never updated again ([cs2-gotchas](../reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop)). Pixel text spends
  one id per character cell, so a HUD with a few dozen text rows is over the cap (IRONFRAME: 5 846 ids, HUD dead in game, 10 Nov 2026; Space
  Racer and Hellmatch use the same helpers and should be counted). Rules: one `<Label id=.. text="{s:v}">` per dynamic text
  (`SetDialogVariableStringForPlayer`: 1 id, 1 call per changed text); no id on static art; one id per bar / marker / list row, restyled by
  classes; a fixed window of row panels for long lists. Count with the mock (`hud=<layout.xml> panelids=950`: it prints
  `HUD panel ids referenced: N of M in the layout` and fails over the number) and make the generator print the layout's id total and fail over a
  budget. IRONFRAME after the rework: 461 ids for a fight HUD, an 8-row garage and five slates (`projects/ironframe-cs2/docs/HUD.md`).
- **Label text** (IRONFRAME since 10 Nov 2026): fonts are those CS2's `game/csgo/panorama/fonts/fonts.conf` loads (Stratum2, `"Noto Sans"`,
  `"Noto Serif"`, Noto Mono, Arial); the Noto `.ttf` files sit in that folder, so a generator can measure real advance widths (PIL
  `ImageFont.getlength`) and bake them for script-side wrapping and fit tests. Style with `font-size`, `font-weight`, `text-transform`,
  `letter-spacing`, `text-align`, `text-shadow: 0px 0px 6px 2.0 #rrggbbaa` (a glow), `white-space: nowrap`. Make the Label one line box tall
  (ascent + descent of the font) and place it so the capitals sit where the design wants them. `hud_check.py --label-font "Family=file.ttf"`
  draws Labels in the real font. (IRONFRAME's Label look is not confirmed in game yet.)
- **Pixel text** (Space Racer): every character is a small image panel **with an id** (see the cap above: keep the total of cells small); the script switches its glyph class (`g65` = A) and the row's colour class (`cW`, `cY`),
  only for characters that changed; rows are `flow-children: right` with `margin-right: −size/10`. Glyph PNGs are 10×10 font pixels saved ×6 (60 px; raise if
  blurry), one per colour per character (`panorama.Hud.glyph_font`, `gtext`, `stext`). Since 0.8.0 a cell can also be a known piece of text (`t<k>`, as wide as its letters): the pieces are the strings in capitals in the script's own message lines,
  read by `tools/hud.py`, and the script cuts a text into as few cells as it can (`textCells`); `test/hud_text_test.mjs` lays the longest names in and checks that every text fits its row.
- **Whole-string images** (Hellmatch): frequent fixed strings (obituaries, mode names, VICTORY…) are pre-rendered as one image each and shown with one class
  (`.TImg.t<n>`); per-character panels only for dynamic text. The string list comes from the core and is baked into the script as an index (`HUD_STRING_INDEX`).
- **Wrapping:** fixed rows have a slot count (Hellmatch 32/24/40/2×56). Script-side wrapping needs real glyph widths: the HUD generator writes them to JSON,
  the build bakes them (`HUD_GLYPH_W`), and the wrap splits at spaces to fit both pixel width and slot count. Names capped at 12 characters on the HUD only.
  (A kill message cut at 40 characters was a full 40-slot row, not a Label limit.)
- **Per-player text size without re-layout** (Hellmatch `!text`): a size class on the screen panel and `transform: scale3d(s, s, 1)` with `transform-origin` at
  the edge each line is anchored to (`0% 0%` left, `100% 0%` right, `50% 0%` centre); the second line of a pair also gets `translatey(9·(s−1) px)` so pairs
  never overlap.
- Pixel art is upscaled ×6 nearest-neighbour before saving so CS2's texture filtering keeps it sharp.

### Positions, gauges and maps

- **Doom-style status bar** (Hellmatch): the original 320×200 screen mapped to a 1440×1080 panel (one Doom pixel = 4.5 × 5.4 px), images switched by class.
- **Class grids for script positioning** (mg_trenchwarfare): precomputed classes `.XCol.x0..x191 { transform: translatex(…) }` and `.XSq.y0..y191 { translatey(…) }`
  (192 steps over 768 px) place a crosshair on a sight map; the script sets one class per axis.
- **Rotating needles:** 72 classes `.GLayer.aN { transform: rotateZ(N·5deg) }` with a 0.12 s transition (mg_trenchwarfare cockpit dials).
- **Minimap dots** (Space Racer, mg_deku_tree): a picture panel plus dots moved by transforms; other cars' dots step 2 map pixels and refresh at 8 Hz
  (`MINIMAP_DOT_HZ`; 4 halves the biggest share of HUD traffic).
- **Cost:** budgets of 600 (Hellmatch) or 900 (Space Racer, where pixel text sends one change per letter) class changes per server tick, HUD refreshed for half the
  players on even ticks and half on odd: [cs_script-notes](../reference/cs_script-notes.md#hud-custom_hud_layout).

### Checking the layout before CS2

`python3 -I create/hud_check.py --addon out/addon --name <layout> [--states states.json] [--out build/hud]` (from Space Racer's `hud_render.py`) lays the xml/css
out like Panorama at 1920, 2333 (21:9) and 1440 (4:3) wide, draws it with the real pictures, marks CS2's zones, and exits 1 on any layout-rule break,
unsupported panel type, duplicate id, id on the top panel, or overlap with CS2's HUD. Run it in the build right after the HUD generator, as a gate.
The states JSON sets classes/text per panel, so every screen state (lobby, race, vote, help) is checked. A text row too long for its slots should fail
the mock test too. Alternative: Hellmatch's `preview/hud_preview.py` renders the real xml/css in headless Chromium by translating Panorama-isms
(`flow-children: right` → flex row, `visibility: collapse` → `display:none`, `<Panel>` → `<div>`, `file://{images}/` → local path); cheap, but it doesn't
model Panorama's alignment rules.

## Loading screens

- **Credit text:** `game\csgo_addons\<addon>\maps\<map>.txt`, first line `COMMUNITYMAPCREDITS:`, then the lines (no rebuild needed).
- **Slides:** `panorama/images/map_icons/screenshots/1080p/<map>.png`, `<map>_1.png` … `_9`. CS2's loading screen (`panorama/scripts/loadingscreen.vts`) plays
  them as a slideshow, 4 s each, from a random one. Ship **at least two**: with one, CS2 showed none of your art. Naming, both ways of producing them
  (Hammer5Tools' `<map>_png.png` + `.vtex`, or plain PNGs) and what's verified: [pipeline.md](../porting/pipeline.md#loading-screen-background-images).
- **Original addons use plain PNGs with no `.vtex`:** referenced from the HUD css preload panel, `<map>.png` compiles to `<map>_png.vtex_c` (Space Racer saw
  `mg_space_racer_png.vtex_c` … `_3_png.vtex_c`); they show from the second load after copying.
- **Making the pictures**: [key-art.md](key-art.md) renders them in Blender from the real map and models.
- **Preload panel** (exact form, Space Racer/Hellmatch; `panorama.Hud.preload`): a 1 px collapsed parent with one child per picture,
  `width: 1px; height: 1px; opacity: 0; visibility: collapse; background-image: url("file://{images}/<path>")` for `map_icons/screenshots/1080p/<map>[_n].png`,
  `overheadmaps/<map>_radar_psd.vtex`, `map_icons/map_icon_<map>.svg`. Pictures are only compiled if something references them.
- **Safe area** on a 1920×1080 slide: slides are scaled to cover the screen, so a 4:3 screen loses 240 px each side and 21:9 crops top and bottom (keep content in
  y 128–952); CS2 draws a 300 px column 20 px from the right (map name, icon, mode, the slide blurred behind it) and the loading bar. Keep content in
  x 252–1348, y 104–948 (Space Racer keeps a fixed logo + controls panel there and changes the panel below per slide).
- [`create/loading.py`](../../create/loading.py): `slides` (cover-scales any pictures to 1920×1080, **deletes stale `<map>*.png` slides first** so an old extra
  slide can't ship, `--css-check` fails if the HUD css doesn't preload every slide), `overlay` (draws CS2's column, bar and the 4:3/21:9 edges on a slide),
  `icon`, `radar`, `workshop`.
- **Map icon:** `panorama/images/map_icons/map_icon_<map>.svg` (white, 64×64), compiled as `map_icon_<map>.vsvg`.

## Radar (minimap)

- Image: `panorama/images/overheadmaps/<map>_radar_psd.png` + `.vtex`, **always lossless** (`BGRA8888`, one mip, no LOD, size limit = the picture's size), written by
  `tools/radarvtex.py` (`loading.py radar`, `tools/radar.py` and the projects' own tools call it). Numbers and reasons: [pipeline.md](../porting/pipeline.md#radar-pictures-lossless).
  Until 24 Dec 2026 the original addons used a flat `<map>_radar.psd` with no `.vtex`; the compiler makes DXT5 of that. In the preload css name the `.vtex`, never a `.psd`.
- Overview: `resource/overviews/<map>.txt` in the **game** folder: `material`, `pos_x`/`pos_y` = world position of the image's top-left corner,
  `scale` = world units per pixel, `rotate`, `zoom`; `"verticalsections"` for stacked maps. CS2 ignores the `material` value (the image is always
  `panorama/images/overheadmaps/<map>_radar_psd`; [cs2-gotchas](../reference/cs2-gotchas.md#hud-radar-loading-screens-and-workshop)).
- **Draw it for the size on the screen, not for the file.** The HUD radar draws the whole picture 2.4 x the radar panel wide x `cl_radar_scale`, whatever its size in pixels (read from `client.dll`, 23 Dec 2026). At 1080p (panel 290 px)
  and scale 0.7 that is 487 screen pixels for the whole map: a 12,800-u map gets 26 u a pixel. So:
  - nothing smaller than 2 to 3 **screen** pixels, no grain, no leaves, no small print: the picture has one mip and one texture tap a pixel, so fine detail crawls when the player turns. A 12-px name in a 1024 picture arrives 6 px high;
  - flat colours by kind (water, field, road, forest as one canopy, ruin, building, wreck) with one light direction and a dark outline; leave crumbs out; soften by half a pixel;
  - look at the picture scaled to 487 px, at a few places and turned, before you compile it: `create/radar_view.py` draws that and measures the crawl.
- **1024 px is enough.** 2048 crawled more at 1080p and 1440p (14.2 against 7.5 at 1080p, Simulated) and only won at 4K with scale 1. 2048 is the largest any stock map uses (de_debris, de_eldorado); Valve's own maps use 1024.
  `scale` counts world units per pixel of the real picture, so doubling the picture halves it. None of this has been compared with a screenshot from CS2 yet (mg_monsoon).
- **Stacked maps (two images):** `radar.run(m, c, tex=radar.textures_for(c), split_z='auto')` from Python (no CLI flag; stage C/D call it without a split).
  `'auto'` histograms the standable floor area by face height (16-unit bins) and takes the longest near-empty height gap (at least 64 units) where
  both sides hold at least 20 % of the floor area and overlap in XY; a single-floor map, a small balcony or floors side by side at different heights
  give no split, and the output is then the same as without the option. A number (`split_z=-495`) sets the height by hand. Faces with their centre at or
  above it go on `<map>_radar_psd.png`, the rest on `<map>_lower_radar_psd.png` (same `pos_x`/`pos_y`/`scale`, a `.vtex` each), and the overview gets
  the key layout of Valve's stacked stock maps (de_nuke, de_vertigo, read with Source 2 Viewer, 20 Dec 2026):
  - `"verticalsections"` { `"default"` { `AltitudeMax`, `AltitudeMin` = split } `"lower"` { `AltitudeMax` = split, `AltitudeMin` } } (outer bounds at least ±10000);
  - `bombA_x`/`bombA_y`, `bombB_x`/`bombB_y`, 0..1 of the image from the top-left: centre of each `func_bomb_target` (`bomb_site_designation` 0 = A,
    1 = B; else a targetname with `site_a`/`site_b`);
  - `inset_left`/`top`/`right`/`bottom`, 0..1: the empty margin between the floors and the image edge.
  `sites=True` / `insets=True` add those keys without a split. Unit tested (`tools/tests/test_radar_sections.py`); whether CS2 switches to the lower
  image on an addon map is **untested** (the stock maps are the only evidence).
- Fit the region to the ground play space, not the whole terrain (mg_trenchwarfare: aerodromes left off, pos −4300/4700, scale 8.40 for 1024 px).
- Don't place `cs_minimap_boundary` entities: CS2 then draws its own minimap instead of your image.
- mg_trenchwarfare's painted radar adds a 16×16 lettered grid (A–P across, 1–16 down) and a `!pos` chat command that prints the player's grid square, to check
  alignment in game. `sv_disable_radar 1` turns the radar off (games with parked pawns: the radar would show everyone in the booth).

- **The kill feed is drawn under a custom HUD** (cs2mapTTT, verified in game 30 Oct 2026): an opaque panel at the top right (`horizontal-align: right; margin-top: 64px`, 480×300) hides it completely, so a map can hide kill notices with no plugin. The Tab scoreboard is also under the custom HUD; the Esc menu's scoreboard is not. A client can still show the feed (without the custom HUD) with `cl_draw_only_deathnotices 1`.
