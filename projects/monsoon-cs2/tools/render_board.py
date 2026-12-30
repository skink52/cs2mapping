"""The artillery board picture, the loading-screen slides, the map icon and the Workshop pictures for mg_monsoon, all drawn from
tools/layout.py through make_radar.py's renderers.

usage: render_board.py [<addon content out>] [--vmap <map.vmap>] [--no-slides] [--no-board] [--workshop | --workshop-only] [--css-check]   default ../out/addon
  writes <addon>/panorama/images/custom_game/mv/board.png        the plotting-table map (printed 1:25 000 look), 1280 px for a
                                                                 640 px panel: the square x, y in [-6400, 6400], NORTH UP,
                                                                 16 x 16 lettered grid = 10 reticle steps per square
         <addon>/panorama/images/custom_game/mv/board_t.png, board_ct.png   the same map turned so the enemy base is at the
                                                                 top (not used by the HUD yet: docs/SCRIPT.md's HUD contract
                                                                 positions markers north-up for both teams; see docs/HUD.md)
         <addon>/panorama/images/map_icons/screenshots/1080p/mg_monsoon.png, _1 .. _7.png    loading slides (1920 x 1080):
                 0 title + how a round runs, 1 the overview (the map as built), 2 the walls, 3 classes + the pilot kit, 4 temple D,
                 5 flying (keys, helmet sight, missiles), 6 the falls, 7 the ground (flags, aid stations, tunnels / sap, grid).
                 Their numbers and names are read from src/ (facts()): a renamed key fails the run. Overhaul 6 W7: 2 / 4 / 6 are
                 tools/mv_shots.py GPU pictures (out/shots/shot_*.png, made first); the map pictures use the generated map
                 (--vmap, default <addon>/maps/mg_monsoon.vmap) through make_radar.use_world.
                 --css-check: fail if the HUD css does not preload every slide (tools/mv_hud.py SLIDES; run mv_hud.py after this)
         <addon>/panorama/images/map_icons/map_icon_mg_monsoon.svg
         ../out/board.json    {ext, steps, px, grid}: what the HUD generator and the script agree on
         ../out/slides/*.png  the slides, and *_cs2.png with CS2's loading column and the 4:3 / 21:9 edges drawn on (loading.py overlay)
         ../out/workshop/mg_monsoon_preview.jpg (1920 x 1080), mg_monsoon_thumb.jpg (1080 x 1080)   --workshop / --workshop-only:
                 key art (the operations map, a drawn gunship silhouette, the title; no converted model art) through loading.py
                 workshop (JPEG under 1 MB); the *_src.png beside them are the unshaded sources

Safe area for slide content: x 252-1348 (the 4:3 cut and CS2's column at 4:3), y 128-952 (the 21:9 cut).
The board's step grid (docs/SCRIPT.md "HUD contract"): step x = floor((worldX + 6400) / 12800 * 160) left to right,
step y = floor((6400 - worldY) / 12800 * 160) top to bottom. mv_hud.py places step k at (k + 0.5) * 640 / 160 px.
"""
import os, sys, json, math, re
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as LY
import make_radar as R
import loading, radarvtex

MAP = 'mg_monsoon'
BOARD_EXT = 6400.0
BOARD_STEPS = 160
BOARD_PX = 640              # size of the map on the HUD (px at 1080 high): 4 px per reticle step (mv_hud.py BOARD_PX)
BOARD_TEX = 1280            # texture size
R.FONT_B = [os.path.join(HERE, 'fonts', 'NotoSansJP-Bold-latin.ttf')] + list(R.FONT_B)      # the HUD's own face, on every machine
font = R.font


def board(out):
    d = os.path.join(out, 'panorama/images/custom_game/mv'); os.makedirs(d, exist_ok=True)
    v = R.View(-BOARD_EXT, BOARD_EXT, 2 * BOARD_EXT / BOARD_TEX, BOARD_TEX, BOARD_TEX)
    im = R.render_topo(v, ss=2, label_scale=1.75, age=0.8)
    # a touch darker and lower in contrast than a slide: the markers and read-outs are what must stand out
    a = np.asarray(im, np.float32) / 255.0
    a = (a - 0.5) * 0.88 + 0.47
    im = Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8))
    # the flags' letters, large enough to match them to the strip above the board
    dr = ImageDraw.Draw(im); q = BOARD_TEX / (2.0 * BOARD_EXT)
    for l, name, (fx, fy) in LY.FLAGS:
        x, y = (fx + BOARD_EXT) * q, (BOARD_EXT - fy) * q
        dr.ellipse((x - 21, y - 21, x + 21, y + 21), fill=(232, 221, 186), outline=(30, 28, 22), width=4); dr.text((x, y), l.upper(), font=font(30), fill=(30, 28, 22), anchor='mm')
    im.save(os.path.join(d, 'board.png'), optimize=True)
    open(os.path.join(d, 'board_png.vtex'), 'w', newline='\n').write(radarvtex.text('panorama/images/custom_game/mv/board.png', BOARD_TEX))      # lossless, like the radar: a picture only a css names comes out as DXT5. mv_hud.py names this .vtex
    # enemy-at-the-top variants: T looks south-east (the firebase), CT north-west (the camp): a half turn apart
    for team, rot in (('ct', 0), ('t', 180)):
        im.rotate(rot).save(os.path.join(d, 'board_%s.png' % team), optimize=True)
    json.dump(dict(ext=BOARD_EXT, steps=BOARD_STEPS, px=BOARD_PX, tex=BOARD_TEX, grid=16, north_up=True),
              open(os.path.join(HERE, '..', 'out', 'board.json'), 'w'))
    # self-check: every flag and both batteries are on the step grid, and two neighbouring flags are not on the same step
    seen = {}
    for l, name, (fx, fy) in LY.FLAGS:
        sx = int((fx + BOARD_EXT) / (2 * BOARD_EXT) * BOARD_STEPS); sy = int((BOARD_EXT - fy) / (2 * BOARD_EXT) * BOARD_STEPS)
        assert 0 <= sx < BOARD_STEPS and 0 <= sy < BOARD_STEPS, l
        assert (sx, sy) not in seen, 'flags %s and %s share a board step' % (l, seen[(sx, sy)])
        seen[(sx, sy)] = l
    for g in LY.firebase()['guns'] + LY.camp()['rockets']:
        assert abs(g[0]) < BOARD_EXT and abs(g[1]) < BOARD_EXT, 'a gun is off the board'
    print('board: %d px map (%d steps of %.2f px shown at %d px) -> %s' % (BOARD_TEX, BOARD_STEPS, BOARD_PX / BOARD_STEPS, BOARD_PX, d))
    return im


# ---------------------------------------------------------------- loading slides
def grease(img, pts, col, width, head=True, alpha=215):
    """a grease-pencil arrow through world points already in pixels: smooth curve, soft wobble, arrow head"""
    P = np.array(pts, float)
    t = np.linspace(0, 1, len(P)); tt = np.linspace(0, 1, 90)
    from scipy.interpolate import CubicSpline
    xs = CubicSpline(t, P[:, 0])(tt); ys = CubicSpline(t, P[:, 1])(tt)
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line(list(zip(xs, ys)), fill=col + (alpha,), width=width, joint='curve')
    if head:
        dx, dy = xs[-1] - xs[-6], ys[-1] - ys[-6]; L = math.hypot(dx, dy) + 1e-6; ux, uy = dx / L, dy / L
        h = width * 3.2
        d.polygon([(xs[-1] + ux * h, ys[-1] + uy * h), (xs[-1] - uy * h * 0.75, ys[-1] + ux * h * 0.75), (xs[-1] + uy * h * 0.75, ys[-1] - ux * h * 0.75)], fill=col + (alpha,))
    # waxy texture: break the stroke up a little
    n = np.random.RandomState(5).rand(img.size[1] // 2 + 1, img.size[0] // 2 + 1)
    n = np.kron(n, np.ones((2, 2)))[:img.size[1], :img.size[0]]
    a = np.asarray(lay).copy(); a[..., 3] = (a[..., 3] * (0.72 + 0.28 * (n > 0.25))).astype(np.uint8)
    img.alpha_composite(Image.fromarray(a))


def plate(img, box, fill=(22, 26, 20, 226), edge=(196, 186, 150, 255), radius=6):
    """a dark olive caption plate with a thin cream keyline and corner ticks"""
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = box
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    ds.rounded_rectangle((x0 + 6, y0 + 8, x1 + 6, y1 + 8), radius, fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    d.rounded_rectangle(box, radius, fill=fill)
    d.rounded_rectangle((x0 + 5, y0 + 5, x1 - 5, y1 - 5), max(1, radius - 3), outline=edge[:3] + (120,), width=1)
    for (cx, cy, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line([(cx + sx * 5, cy + sy * 22), (cx + sx * 5, cy + sy * 5), (cx + sx * 22, cy + sy * 5)], fill=edge, width=2)
    img.alpha_composite(lay)


def tracked(d, xy, s, f, fill, track=0.0, anchor='l'):
    """text with letter spacing; returns the width drawn"""
    ws = [f.getlength(c) for c in s]; sp = f.size * track
    W = sum(ws) + sp * (len(s) - 1)
    x = xy[0] - (W / 2 if anchor == 'm' else W if anchor == 'r' else 0)
    for c, w in zip(s, ws):
        d.text((x, xy[1]), c, font=f, fill=fill, anchor='ls'); x += w + sp
    return W


def wrap(d, xy, s, f, fill, width, lead=1.32):
    x, y = xy; line = ''
    for w in s.split(' '):
        t = (line + ' ' + w).strip(' ')
        if f.getlength(t) > width and line:
            d.text((x, y), line, font=f, fill=fill, anchor='ls'); y += f.size * lead; line = w
        else: line = t
    if line: d.text((x, y), line, font=f, fill=fill, anchor='ls'); y += f.size * lead
    return y


def stamp(img, xy, text, rot=-8, col=(170, 40, 30), size=30):
    f = font(size); w = int(f.getlength(text) * 1.12) + 40; h = int(size * 1.9)
    t = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(t)
    d.rectangle((3, 3, w - 4, h - 4), outline=col + (220,), width=4)
    tracked(d, (w / 2, h / 2 + size * 0.36), text, f, col + (225,), 0.06, 'm')
    n = np.random.RandomState(3).rand(h, w)
    a = np.asarray(t).copy(); a[..., 3] = (a[..., 3] * (n > 0.16)).astype(np.uint8)
    t = Image.fromarray(a).rotate(rot, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(t, (int(xy[0] - t.size[0] / 2), int(xy[1] - t.size[1] / 2)))


def table_light(im, cx=0.42, cy=0.45, strength=0.62):
    """the map lying on a table under a lamp: warm centre, falling off to dark olive at the edges"""
    a = np.asarray(im.convert('RGB'), np.float32) / 255.0
    h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w * cx) / (w * 0.62), (yy - h * cy) / (h * 0.78))
    k = np.clip(1.06 - strength * r ** 1.7, 0.16, 1.06)[..., None]
    a = a * k * np.array([1.0, 0.975, 0.90]) + (1 - np.clip(k, 0, 1)) * np.array([0.020, 0.030, 0.020])
    return Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8)).convert('RGBA')


TITLE_F = lambda s: font(s, weight='Bold')
REG_F = lambda s: font(s, weight='Regular')
SEMI_F = lambda s: font(s, weight='SemiBold')
CREAM, KHAKI, GREEN, AMBER, BODY, DIM = (240, 232, 204), (196, 186, 150), (160, 200, 150), (240, 176, 84), (226, 220, 198), (150, 156, 132)
RED = (214, 64, 48)
SAFE = (252, 128, 1348, 952)          # x 252-1348 (4:3 cut + CS2's column at 4:3), y 128-952 (21:9 cut): loading.py overlay


# ---------------------------------------------------------------- the numbers the slides print, read from the script source
# (the slides follow the script: a changed number in src/ changes the slide; a renamed key fails here instead of printing a stale one)
def _src():
    d = os.path.join(HERE, '..', 'src')
    return ''.join(open(os.path.join(d, f), encoding='utf-8').read() for f in sorted(os.listdir(d)) if f.endswith('.js'))


def facts():
    import re
    s = _src()
    def num(key, after=None):
        t = s[s.index(after):] if after else s
        m = re.search(r'(?<![A-Z_])%s\s*[:=]\s*([\d.]+)' % key, t)
        assert m, 'render_board: %s not found in src/' % key
        v = float(m.group(1)); return int(v) if v == int(v) else v
    F = dict(tickets=num('TICKETS', 'CONQUEST: {'), death=num('DEATH_COST'), bleed_flags=num('BLEED_FLAGS'), bleed_s=num('BLEED_SECONDS'),
             round_min=num('ROUND_SECONDS') // 60, cap_s=num('CAPTURE_SECONDS'), cap_max=num('CAPTURE_MAX'),
             prep=num('PREP_SECONDS'), wave_min=num('BASE', 'WAVE: {'), wave_cap=num('CAP', 'WAVE: {') + num('HOLD_WAIT', 'WAVE: {'),
             aid_cd=num('COOLDOWN', 'CONFIG.AID = {'), gate=num('GATE', 'Object.assign(CONFIG.HELI.MSL'), lock_s=num('LOCK_TIME'),
             msl=num('COUNT', 'CONFIG.HELI_MODELS.apache.MSL'), respawn=num('CONFIG.HELI.RESPAWN'))
    # overhaul 6 W7: the classes and weapons as S2 / S3 left them, read from src/ (03_cfg_game CLASSES, 00_config KITS / PISTOL_NAME /
    # REQ / UNLOCKS, 05_cfg_game2 PILOT_PISTOL_NAME); a renamed key or a new shape fails here instead of printing a stale slide
    kits = {}
    for k, n2, n3 in re.findall(r'^\s*(\w+):\s*\{ label: "[^"]*",\s*weapon: \{[^}]*\},\s*name: \{ 2: "([^"]+)", 3: "([^"]+)" \}', s, re.M):
        kits.setdefault(k, (n2, n3))
    cls = []
    i0 = s.index('CLASSES: {'); i1 = s.index('CLASS_ORDER', i0)
    for m in re.finditer(r'^\s*(\w+):\s*\{ label: "([^"]+)",\s*kit: "(\w+)"(?:,\s*up: "(\w+)")?(?:,\s*max: (\d+))?.*?card: "([^"]*)" \}', s[i0:i1], re.M):
        cls.append(dict(id=m.group(1), label=m.group(2), kit=m.group(3), up=m.group(4), max=int(m.group(5)) if m.group(5) else None, card=m.group(6)))
    order = re.search(r'CLASS_ORDER: \[([^\]]+)\]', s).group(1)
    order = [w.strip().strip('"') for w in order.split(',')]
    assert [c['id'] for c in cls] == order and len(cls) >= 3, 'render_board: CLASSES in src/ changed shape: %s' % [c['id'] for c in cls]
    assert all(c['kit'] in kits or c['kit'] == 'pilot' for c in cls), 'render_board: a class kit has no name in KITS'
    pist = re.search(r'PISTOL_NAME: \{ 2: "([^"]+)", 3: "([^"]+)" \}', s).groups()
    # (25 Dec) the period guns: src/09_cfg_own_guns.js renames kits and the PAVN pistol after CONFIG was read; the slides print those names
    og = re.search(r'CONFIG\.OWN_GUNS = \{ ON: (true|false), RPD: (true|false), BOLT: (true|false), SMG: (true|false) \}', s)
    if og and og.group(1) == 'true':
        o = s[og.end():]; rp = og.group(2) == 'true'      # (mv-2.5) every change goes through ownSet(K.<kit>, { ... name: { 2: .., 3: .. } })
        pick = lambda t: re.sub(r'O\.RPD \? ("[^"]+") : ("[^"]+")', r'\1' if rp else r'\2', t)
        new = re.findall(r'ownSet\(K\.(\w+), \{[^;]*?name: \{ 2: "([^"]+)", 3: "([^"]+)" \}', pick(o)); p2 = re.search(r'ownSet\(CONFIG\.PISTOL_NAME, \{ 2: "([^"]+)"', o); rpd = re.search(r'"(RPD)"', o)
        assert len(new) >= 4 and p2 and rpd, 'render_board: 09_cfg_own_guns.js changed shape'
        for k, n2, n3 in new:
            if (og.group(3) == 'true' or k not in ('scout', 'awp')) and (og.group(4) == 'true' or k != 'smg'): kits[k] = (n2, n3)
        if og.group(2) == 'true': kits['mg'] = (rpd.group(1), kits['mg'][1])
        pist = (p2.group(1), pist[1])
        # (mv-2.6) a class whose rifle differs by side: CONFIG.OWN_GUNS.LOOK, once SIDES is on
        if og.group(3) == 'true' and re.search(r'CONFIG\.OWN_GUNS\.SIDES = true;', s):
            look = re.search(r'CONFIG\.OWN_GUNS\.LOOK = \{(.*?)\};', s).group(1); by = re.findall(r'(weapon_\w+): \{ ([23]): \["[^"]+", "([^"]+)"\]', look); assert len(by) == 2, 'render_board: OWN_GUNS.LOOK changed shape'
            for c, side, nm in by:
                k = {'weapon_ssg08': 'scout', 'weapon_awp': 'awp'}[c]; kits[k] = (nm, kits[k][1]) if side == '2' else (kits[k][0], nm)
    m4s = kits.get('m4s')
    for k in ('rifle', 'ak', 'awp', 'mg', 'scout', 'smg'): assert k in kits, 'render_board: KITS.%s missing' % k
    F.update(kits=kits, classes=cls, pistol=pist, pilot_pistol=kits['smg'], m4s=m4s)      # a pilot carries the medic's submachine gun (mv-2.12; the pilots' own pistol table is gone, and asking for it stopped every slide)
    # W7 review (W7-R1): the aid line follows CONFIG.AID's CAPTURE / DEPLOY flags (overhaul 4 turned the capture gift off, DEPLOY on)
    aid = re.search(r'CONFIG\.AID = \{[^}]*\}', s); assert aid, 'render_board: CONFIG.AID not found in src/'
    fl = lambda k: (re.search(r'\b%s: (true|false)' % k, aid.group(0)) or [None, 'false'])[1] == 'true'
    F.update(aid_capture=fl('CAPTURE'), aid_deploy=fl('DEPLOY'))
    return F


# ---------------------------------------------------------------- drawing helpers
def keycap(d, x, ym, label, f=None, col=CREAM):
    """a key outline with its name; returns the width"""
    f = f or TITLE_F(17); w = f.getlength(label) + 20
    d.rounded_rectangle((x, ym - 16, x + w, ym + 16), 5, outline=col + (255,), width=2)
    d.text((x + w / 2, ym), label, font=f, fill=col + (255,), anchor='mm')
    return w


def keys(d, x, ym, combo, f=None):
    """'SHIFT + MOUSE1' -> two caps with a plus between"""
    f = f or TITLE_F(17); parts = combo.split(' + ')
    for i, k in enumerate(parts):
        if i: d.text((x + 4, ym), '+', font=TITLE_F(18), fill=DIM + (255,), anchor='lm'); x += 20
        x += keycap(d, x, ym, k, f) + 4
    return x


def numdisc(d, x, y, n, col=AMBER, r=22):
    d.ellipse((x, y, x + 2 * r, y + 2 * r), outline=col + (255,), width=3)
    d.text((x + r, y + r + 1), str(n), font=TITLE_F(int(r * 1.25)), fill=col + (255,), anchor='mm')


def darken(im, k=0.62, tint=(1.0, 0.98, 0.92)):
    a = np.asarray(im.convert('RGB'), np.float32) * np.array(tint) * k
    return Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert('RGBA')


def full_view():
    upp = 2 * BOARD_EXT / loading.W                            # the whole valley across the slide, no ground beyond the raster
    return R.View(-BOARD_EXT, 540 * upp, upp, loading.W, loading.H)


def title_plate(im, box, title, sub, size=60, subcol=GREEN):
    plate(im, box)
    d = ImageDraw.Draw(im); x0, y0, x1, y1 = box
    tracked(d, (x0 + 30, y0 + 24 + size), title, TITLE_F(size), CREAM + (255,), 0.04)
    tracked(d, (x0 + 32, y1 - 26), sub, font(17), subcol + (255,), 0.10)
    return d


# ---------------------------------------------------------------- slide 1: the title and how a round runs
def slide_round(F):
    v = full_view()
    im = table_light(R.render_topo(v, ss=1, label_scale=1.7, grid_labels=False, age=1.0))
    px = v.px
    B = dict((l, c) for l, n, c in LY.FLAGS)
    blue, red = (38, 84, 190), (190, 44, 34)
    grease(im, [px(*LY.pol(LY.CT_BASE, 900, 150)), px(2100, -2300), px(900, -2500), px(B['e'][0] + 420, B['e'][1] - 40)], blue, 9)
    grease(im, [px(*LY.pol(LY.CT_BASE, 900, 120)), px(3050, -900), px(2900, 200), px(B['d'][0] + 60, B['d'][1] - 430)], blue, 9)
    grease(im, [px(*LY.pol(LY.T_BASE, 800, -20)), px(-2300, 2800), px(-1300, 2650), px(B['c'][0] - 430, B['c'][1] + 30)], red, 9)
    grease(im, [px(*LY.pol(LY.T_BASE, 800, -70)), px(-3100, 1300), px(-2800, 200), px(B['a'][0] - 60, B['a'][1] + 430)], red, 9)
    c = px(*B['b']); d = ImageDraw.Draw(im)
    for r_ in (62, 70): d.ellipse([c[0] - r_, c[1] - r_ * 0.86, c[0] + r_, c[1] + r_ * 0.86], outline=(20, 20, 20, 220), width=3)
    stamp(im, (1170, 600), 'OPERATIONS MAP  1:25 000', rot=-5, size=24)
    plate(im, (268, 134, 1040, 330))
    d = ImageDraw.Draw(im)
    tracked(d, (300, 182), 'SONG MUA VALLEY  /  1968', font(22), KHAKI + (255,), 0.22)
    tracked(d, (298, 264), 'MONSOON VALLEY', TITLE_F(80), CREAM + (255,), 0.02)
    d.line([(300, 282), (1008, 282)], fill=KHAKI + (150,), width=2)
    tracked(d, (300, 312), 'CONQUEST   5 FLAGS   %d TICKETS A SIDE   %d-MINUTE ROUNDS' % (F['tickets'], F['round_min']), font(17), GREEN + (255,), 0.10)
    # how a round runs: four steps
    nb = '\u00a0'                                              # no break inside "15 s"
    steps = [('PREP', '%d%ss in the briefing room. MOUSE1 / MOUSE2 picks your class, R your deploy point. Flags are locked.' % (F['prep'], nb)),
             ('WAVES', 'The battle opens for both sides at once. The dead redeploy together in waves every %d-%d%ss.' % (F['wave_min'], F['wave_cap'], nb)),
             ('CAPTURE', 'Stand in the ring on foot: %d%ss alone, faster with up to%s%d. One man is enough. With enemies inside, the side with more men gets it.'
              % (F['cap_s'], nb, nb, F['cap_max'])),
             ('TICKETS', '%d a side, a death costs %d. Hold %d of 5 flags and the enemy bleeds. 0 tickets or %d%sminutes ends it.'
              % (F['tickets'], F['death'], F['bleed_flags'], F['round_min'], nb))]
    x0, y0, x1, y1 = 268, 628, 1340, 936; cw = (x1 - x0 - 24) / 4
    plate(im, (x0, y0, x1, y1))
    d = ImageDraw.Draw(im)
    tracked(d, (x0 + 28, y0 + 44), 'HOW A ROUND RUNS', font(18), AMBER + (255,), 0.20)
    d.line([(x0 + 28, y0 + 58), (x1 - 28, y0 + 58)], fill=KHAKI + (90,), width=1)
    for i, (name, txt) in enumerate(steps):
        x = x0 + 28 + i * cw
        if i: d.line([(x - 14, y0 + 78), (x - 14, y1 - 24)], fill=KHAKI + (90,), width=1)
        numdisc(d, x, y0 + 76, i + 1, r=19)
        tracked(d, (x + 50, y0 + 108), name, TITLE_F(28), CREAM + (255,), 0.08)
        wrap(d, (x, y0 + 154), txt, REG_F(19), BODY + (255,), cw - 26, lead=1.36)
    return im.convert('RGB')


# ---------------------------------------------------------------- slide 2: classes and the pilot kit
# overhaul 6 W7: the S3 classes (INFANTRY, SNIPER, SUPPORT, PILOT) and the S2 armory, every name and number read from src/ (facts())


def slide_classes(F):
    upp = 5.0
    cx, cy = -2000.0, 1700.0                                  # the camp's tunnels, the village and the paddies behind the table
    v = R.View(cx - 960 * upp, cy + 540 * upp, upp, loading.W, loading.H)
    im = table_light(R.render_topo(v, ss=1, label_scale=2.4, grid_labels=False, age=1.0), cx=0.55, cy=0.5, strength=0.7)
    im = darken(im, 0.8)
    # (the sheets with the classes: warfare/slides_monsoon.py s_classes; no points or prices, they are the server's)
    return im.convert('RGB')


# ---------------------------------------------------------------- slide 3: flying
def sight(im, cx, cy):
    """a schematic of the pilot's helmet sight (our own drawing of the parts docs/HUD.md lists), about 420 x 440 px round (cx, cy)"""
    G = (120, 232, 140); lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    g = G + (235,); gd = G + (150,); f13 = SEMI_F(14); f22 = TITLE_F(24); redc = (236, 60, 46, 255)
    # warning lamp
    d.rectangle((cx - 66, cy - 206, cx + 66, cy - 180), fill=(200, 52, 40, 235))
    d.text((cx, cy - 193), 'LOW RPM', font=TITLE_F(17), fill=(255, 236, 226, 255), anchor='mm')
    # bank scale: an arc over the top with ticks, the pointer under it
    R_, oy = 170, cy + 44
    d.arc((cx - R_, oy - R_, cx + R_, oy + R_), 232, 308, fill=g, width=2)
    for a in (235, 250, 260, 270, 280, 290, 305):
        L = 14 if a in (235, 270, 305) else 8
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        d.line([(cx + ca * R_, oy + sa * R_), (cx + ca * (R_ + L), oy + sa * (R_ + L))], fill=g, width=2)
    d.polygon([(cx, oy - R_ + 4), (cx - 8, oy - R_ + 18), (cx + 8, oy - R_ + 18)], fill=g)
    # one pitch rung above, the horizon line, boresight and flight-path marker
    yy = cy - 66
    for sgn in (-1, 1):
        d.line([(cx + sgn * 34, yy), (cx + sgn * 96, yy)], fill=gd, width=2); d.line([(cx + sgn * 96, yy), (cx + sgn * 96, yy + 8)], fill=gd, width=2)
        d.text((cx + sgn * 112, yy), '10', font=f13, fill=gd, anchor='mm')
        d.line([(cx + sgn * 40, cy), (cx + sgn * 112, cy)], fill=g, width=2)
    d.line([(cx - 14, cy), (cx + 14, cy)], fill=g, width=2); d.line([(cx, cy - 14), (cx, cy + 14)], fill=g, width=2)
    d.ellipse((cx - 24, cy + 20, cx - 10, cy + 34), outline=g, width=2)
    d.line([(cx - 36, cy + 27), (cx - 24, cy + 27)], fill=g, width=2); d.line([(cx - 10, cy + 27), (cx + 2, cy + 27)], fill=g, width=2)
    # IAS and radar altitude
    for bx, lab, val, sub in ((cx - 202, 'IAS KM/H', '118', ''), (cx + 122, 'RALT M', '42', '+2.4 M/S')):
        d.text((bx + 1, cy - 46), lab, font=f13, fill=g, anchor='ls')
        d.rectangle((bx, cy - 40, bx + 80, cy + 2), outline=g, width=2)
        d.text((bx + 40, cy - 19), val, font=f22, fill=(236, 240, 226, 255), anchor='mm')
        if sub: d.text((bx + 80, cy + 24), sub, font=f13, fill=g, anchor='rs')
    # a lock on a helicopter low and right of the nose
    tx, ty = cx + 82, cy + 56
    d.rectangle((tx - 22, ty - 22, tx + 22, ty + 22), outline=redc, width=3)
    d.polygon([(tx, ty - 11), (tx + 11, ty), (tx, ty + 11), (tx - 11, ty)], outline=redc, width=2)
    d.rectangle((tx - 60, ty + 30, tx + 60, ty + 54), fill=(176, 36, 28, 235))
    d.text((tx, ty + 42), 'MOUSE1 MISSILE', font=TITLE_F(15), fill=(255, 238, 228, 255), anchor='mm')
    # torque / rotor rpm / collective
    for i, (lab, v_) in enumerate((('TQ', 0.82), ('NR', 0.97), ('COL', 0.6))):
        bx, by = cx - 200 + i * 30, cy + 66
        d.rectangle((bx, by, bx + 16, by + 106), outline=g, width=2)
        d.rectangle((bx + 4, by + 102 - 98 * v_, bx + 12, by + 102), fill=gd)
        d.text((bx + 8, by + 126), lab, font=f13, fill=g, anchor='ms')
    # slip ball, the two lamps, the airframe bar and weapons line
    d.rounded_rectangle((cx - 50, cy + 142, cx + 30, cy + 160), 9, outline=g, width=2); d.ellipse((cx - 18, cy + 143, cx - 2, cy + 159), fill=g)
    d.rounded_rectangle((cx + 54, cy + 128, cx + 206, cy + 154), 3, outline=gd, width=2)
    d.text((cx + 130, cy + 142), 'R  HOVER HOLD', font=f13, fill=gd, anchor='mm')
    d.rounded_rectangle((cx + 54, cy + 162, cx + 206, cy + 188), 3, outline=g, width=2)
    d.text((cx + 130, cy + 176), 'F  COCKPIT', font=f13, fill=g, anchor='mm')
    d.text((cx - 202, cy + 224), 'AIRFRAME', font=f13, fill=g, anchor='ls')
    for k in range(10):
        x = cx - 128 + k * 15; d.rectangle((x, cy + 212, x + 11, cy + 224), fill=(G + (220,)) if k < 7 else None, outline=gd, width=1)
    d.text((cx + 206, cy + 224), 'MSL 4', font=SEMI_F(16), fill=g, anchor='rs')
    im.alpha_composite(lay)


CTRL_ROWS = [
    ('SPACE / CTRL', 'collective up / down: it stays put'),
    ('W / S', 'nose down / up: trim holds it'),
    ('A / D', 'bank: the SAS levels you'),
    ('MOUSE', 'pedals: the nose follows your view'),
    ('SHIFT', 'held: free look'),
    ('R', 'hover hold on / off'),
    ('F', 'cockpit / chase view'),
    ('MOUSE1', 'rockets along the nose; on LOCK: a missile'),      # (one key since overhaul 4: src/30_heli.js tickMissileSeat)
    ('MOUSE2', 'gun: Mi-8 nose, Apache chin (no gunner)'),
]


def slide_flying(F):
    upp = 4.2
    cx, cy = LY.CT_BASE[0] - 900, LY.CT_BASE[1] + 500      # the firebase pads under the plates
    v = R.View(cx - 960 * upp, cy + 540 * upp, upp, loading.W, loading.H)
    im = table_light(R.render_topo(v, ss=1, label_scale=2.2, grid_labels=False, age=1.0), cx=0.62, cy=0.5, strength=0.7)
    im = darken(im, 0.78)
    title_plate(im, (268, 134, 1340, 266), 'FLYING',
                'US AH-64 APACHE  /  PAVN Mi-8TV,  EACH WITH A GUN, ROCKETS AND %d GUIDED MISSILES' % F['msl'])
    # the keys
    x0, y0, x1, y1 = 268, 290, 878, 936
    plate(im, (x0, y0, x1, y1))
    d = ImageDraw.Draw(im)
    tracked(d, (x0 + 28, y0 + 42), 'PILOT KEYS  (SIMULATED FLIGHT)', font(17), AMBER + (255,), 0.16)
    d.line([(x0 + 28, y0 + 56), (x1 - 28, y0 + 56)], fill=KHAKI + (90,), width=1)
    y = y0 + 88
    for k, txt in CTRL_ROWS:
        keys(d, x0 + 28, y, k)
        d.text((x0 + 214, y + 1), txt, font=REG_F(20), fill=BODY + (255,), anchor='lm')
        y += 42
    d.line([(x0 + 28, y - 14), (x1 - 28, y - 14)], fill=KHAKI + (90,), width=1)
    y += 14
    notes = ['LOCK: an enemy helicopter in the sight, nose within %d°.' % F['gate'],
             'Engine out: collective down, flare to land.',
             'Your pad repairs and re-arms. Lost: back in %d s.' % F['respawn']]
    for ln in notes:
        d.text((x0 + 28, y), ln, font=REG_F(19), fill=GREEN + (255,), anchor='ls'); y += 28
    # the helmet sight
    sx0, sy0, sx1, sy1 = 896, 290, 1340, 936
    plate(im, (sx0, sy0, sx1, sy1), fill=(14, 20, 16, 236))
    d = ImageDraw.Draw(im)
    tracked(d, (sx0 + 28, sy0 + 42), 'HELMET SIGHT', font(17), AMBER + (255,), 0.16)
    d.line([(sx0 + 28, sy0 + 56), (sx1 - 28, sy0 + 56)], fill=KHAKI + (90,), width=1)
    sight(im, (sx0 + sx1) / 2, sy0 + 272)
    d = ImageDraw.Draw(im)
    y = sy0 + 532
    d.line([(sx0 + 28, y - 26), (sx1 - 28, y - 26)], fill=KHAKI + (90,), width=1)
    for col, ln in ((BODY, 'Airspeed, radar altitude, torque, rotor'), (BODY, 'rpm, collective and warning lamps.'),
                    (AMBER, 'Amber diamond: MSL SEEKING.'), ((240, 106, 90), 'Red box: LOCK - FIRE.'),
                    (BODY, 'Locked on you: MSL LOCK / MISSILE.')):
        d.text((sx0 + 28, y), ln, font=REG_F(18), fill=col + (255,), anchor='ls'); y += 25
    return im.convert('RGB')


# ---------------------------------------------------------------- slide 4: the ground
def dashed(d, pts, col, width, dash=16, gap=10):
    """a dashed polyline through pixel points"""
    left = float(dash); on = True                              # what is left of the current dash or gap
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        L = math.hypot(bx - ax, by - ay); t = 0.0
        while L - t > 1e-6:
            step = min(left, L - t); t1 = t + step
            if on: d.line([(ax + (bx - ax) * t / L, ay + (by - ay) * t / L), (ax + (bx - ax) * t1 / L, ay + (by - ay) * t1 / L)], fill=col, width=width)
            left -= step; t = t1
            if left <= 1e-6: on = not on; left = float(dash if on else gap)


def aid_cross(d, c, s=13):
    x, y = c
    d.rounded_rectangle((x - s - 4, y - s - 4, x + s + 4, y + s + 4), 4, fill=(244, 238, 222, 245), outline=(30, 30, 30, 255), width=2)
    d.rectangle((x - s + 2, y - 4, x + s - 2, y + 4), fill=(196, 30, 30, 255)); d.rectangle((x - 4, y - s + 2, x + 4, y + s - 2), fill=(196, 30, 30, 255))


def slide_ground(F):
    # framed on the fighting ground (bases, tunnels and the sap inside the safe area); the right edge, beyond the 12 800-u square,
    # fades to dark (it only shows under CS2's column at 16:9)
    upp = 7.8
    v = R.View(-4400 - SAFE[0] * upp, 3300 + SAFE[1] * upp, upp, loading.W, loading.H); px = v.px
    sat, _ = R.render_sat(v, ss=1, labels=False, grid=False, dim_outside=False, flag_badges=True, label_scale=1.6)
    a = np.asarray(sat.convert('RGB'), np.float32) / 255.0
    h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    a = a * np.array([1.06, 0.98, 0.84]) + np.array([0.05, 0.035, 0.0])
    r = np.hypot((xx - 800) / (w * 0.62), (yy - h * 0.5) / (h * 0.80))
    a *= np.clip(1.04 - 0.62 * r ** 1.8, 0.14, 1.04)[..., None] * 0.9
    a *= np.clip(1.0 - (xx - 1480) / 260.0, 0.25, 1.0)[..., None]          # fade out toward CS2's column / the raster's edge
    im = Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8)).convert('RGBA')
    # the 16 x 16 grid (800 u squares): the minimap's and !pos's
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    sq = 2 * BOARD_EXT / 16
    for k in range(17):
        X = px(-BOARD_EXT + k * sq, 0)[0]; Y = px(0, BOARD_EXT - k * sq)[1]
        dl.line([(X, 0), (X, h)], fill=(250, 244, 220, 64), width=1); dl.line([(0, Y), (w, Y)], fill=(250, 244, 220, 64), width=1)
    im.alpha_composite(lay)
    # tunnels and the sap
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    tcol, ccol = (238, 128, 64), (120, 178, 255)
    for sysd in LY.TUNNEL_SYSTEMS:
        col = tcol if sysd['team'] == 't' else ccol
        for g in sysd['galleries']:
            P = [px(*p) for p in g]
            dashed(dl, P, (0, 0, 0, 210), 9); dashed(dl, P, col + (255,), 5)
        for p in sysd['portals']:
            c = px(*p); dl.rectangle((c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7), fill=col + (255,), outline=(0, 0, 0, 255), width=2)
        if sysd.get('chamber'):
            c = px(*sysd['chamber']); dl.ellipse((c[0] - 10, c[1] - 10, c[0] + 10, c[1] + 10), fill=(0, 0, 0, 160), outline=col + (255,), width=3)
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    # aid stations (the crate of LAYOUT.aid in out/layout.json, written by make_map)
    try: aid = json.load(open(os.path.join(HERE, '..', 'out', 'layout.json')))['aid']
    except Exception: aid = {}
    for l, pd in sorted(aid.items()):
        c = px(pd['pos'][0], pd['pos'][1]); aid_cross(d, c, 9)
    # flag names: a plate at a set offset from the badge, kept inside the safe area
    off = {'a': (0, 70), 'b': (150, 60), 'c': (0, 72), 'd': (0, -70), 'e': (-170, 0)}
    for l, name, (fx, fy) in LY.FLAGS:
        c = px(fx, fy); ox, oy = off.get(l, (0, 70))
        f = TITLE_F(23); txt = l.upper() + '  ' + name.upper(); wd = f.getlength(txt) * 1.12 + 26
        xc = min(max(c[0] + ox, SAFE[0] + wd / 2 + 6), SAFE[2] - wd / 2 - 6); yc = c[1] + oy
        lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        dl.rounded_rectangle((xc - wd / 2, yc - 18, xc + wd / 2, yc + 18), 4, fill=(18, 22, 16, 220), outline=KHAKI + (160,), width=1)
        im.alpha_composite(lay); d = ImageDraw.Draw(im)
        tracked(d, (xc, yc + 8), txt, f, CREAM + (255,), 0.08, 'm')
    for cen, name, col, o in ((LY.CT_BASE, 'US FIREBASE', R.CT_COL, (-130, -118)), (LY.T_BASE, 'PAVN CAMP', R.T_COL, (40, 150))):
        c = px(cen[0], cen[1]); f = TITLE_F(22); x_, y_ = c[0] + o[0], c[1] + o[1]
        tracked(d, (x_ + 2, y_ + 2), name, f, (0, 0, 0, 230), 0.14, 'm'); tracked(d, (x_, y_), name, f, col + (255,), 0.14, 'm')
    # grid letters / numbers along the safe edges
    fg = TITLE_F(16)
    for k in range(16):
        X = px(-BOARD_EXT + (k + 0.5) * sq, 0)[0]
        if SAFE[0] + 40 < X < SAFE[2] - 14:
            d.rounded_rectangle((X - 12, SAFE[1] + 4, X + 12, SAFE[1] + 28), 3, fill=(18, 22, 16, 210))
            d.text((X, SAFE[1] + 16), chr(65 + k), font=fg, fill=CREAM + (255,), anchor='mm')
        Y = px(0, BOARD_EXT - (k + 0.5) * sq)[1]
        if SAFE[1] + 40 < Y < SAFE[3] - 14:
            d.rounded_rectangle((SAFE[0] + 4, Y - 12, SAFE[0] + 34, Y + 12), 3, fill=(18, 22, 16, 210))
            d.text((SAFE[0] + 19, Y), str(k + 1), font=fg, fill=CREAM + (255,), anchor='mm')
    # title (top right) and the legend (left, between the tunnels and the paddies)
    plate(im, (930, 150, 1340, 262))
    d = ImageDraw.Draw(im)
    tracked(d, (956, 214), 'THE GROUND', TITLE_F(52), CREAM + (255,), 0.04)
    tracked(d, (958, 244), 'FLAGS, AID, TUNNELS, GRID', font(16), GREEN + (255,), 0.12)
    x0, y0, x1, y1 = 300, 376, 664, 722          # (W7 review: one more aid line)
    plate(im, (x0, y0, x1, y1))
    d = ImageDraw.Draw(im)
    y = y0 + 44; lx = x0 + 62; fr, fs = REG_F(18), SEMI_F(18)
    aid_cross(d, (x0 + 34, y - 7), 9)
    d.text((lx, y), 'AID STATION AT EVERY FLAG', font=fs, fill=CREAM + (255,), anchor='ls'); y += 25
    aid_ln = ['a medi-shot every %d s at a flag' % F['aid_cd'], 'you hold']
    if F['aid_capture']: aid_ln[1] += ', one free on capture'
    if F['aid_deploy']: aid_ln.append('every soldier also deploys with one')
    for ln in aid_ln:
        d.text((lx, y), ln, font=fr, fill=BODY + (255,), anchor='ls'); y += 25
    y += 8
    for col, head, rest in ((tcol, 'PAVN TUNNELS', ['from the camp: paddies trail,', 'village road, village yard (C)']),
                            (ccol, 'US SAP', ['firebase wire to the crash', 'site (E), with fighting positions'])):
        dashed(d, [(x0 + 20, y - 7), (x0 + 50, y - 7)], col + (255,), 5, 10, 6)
        d.text((lx, y), head, font=fs, fill=col + (255,), anchor='ls'); y += 25
        for ln in rest: d.text((lx, y), ln, font=fr, fill=BODY + (255,), anchor='ls'); y += 25
        y += 8
    d.text((x0 + 22, y), 'GRID A-P / 1-16: the minimap, !pos', font=fr, fill=GREEN + (255,), anchor='ls')
    return im.convert('RGB')


def grid_ref(x, y):
    E = BOARD_EXT; u = min(max((x + E) / (2 * E), 0), 0.9999); w = min(max((E - y) / (2 * E), 0), 0.9999)
    return chr(65 + int(u * 16)) + str(1 + int(w * 16))


# the W of WARFARE cut by Monsoon's front line (design/warfare/export/icons)
ICON = ('M54.17 33.59L56.85 7.29L59.03 4.74L59.03 3L48.24 3L48.24 4.74L49.77 7.29L47.52 29.39L45.94 29.39L42.13 7.29L41.4 3L26.78 3L26.78 4.74L29.03 7.29L30.77'
        ' 17.43L26.27 37.68L24.77 37.68L20.33 7.29L21.21 4.74L21.21 3L4.97 3L4.97 4.74L7.22 7.29L11.07 33.62L11.48 33.83L12.24 34.23L12.99 34.66L13.72 35.1L14.'
        '45 35.55L15.16 36L15.86 36.45L16.55 36.89L17.24 37.32L17.91 37.74L18.57 38.14L19.22 38.52L19.86 38.87L20.48 39.2L21.1 39.48L21.7 39.74L22.28 39.96L22.'
        '85 40.14L23.41 40.29L23.96 40.4L24.5 40.48L25.03 40.52L25.56 40.52L26.1 40.49L26.63 40.43L27.18 40.33L27.73 40.2L28.3 40.03L28.88 39.82L29.48 39.57L30'
        '.09 39.3L30.71 38.98L31.34 38.64L31.99 38.27L32.65 37.88L33.31 37.47L33.99 37.04L34.68 36.6L35.38 36.15L36.09 35.7L36.81 35.25L37.54 34.81L38.28 34.37'
        'L39.04 33.96L39.8 33.57L40.58 33.2L41.38 32.86L42.18 32.56L43 32.3L43.83 32.08L44.68 31.91L45.53 31.79L46.39 31.72L47.25 31.71L48.11 31.76L48.97 31.86'
        'L49.81 32.01L50.65 32.22L51.47 32.47L52.29 32.76L53.08 33.08L53.87 33.44L54.17 33.59ZM35.06 42.38L38.26 61L51.37 61L53.61 39.09L53.56 39.07L52.92 38.7'
        'L52.28 38.36L51.66 38.04L51.05 37.77L50.46 37.52L49.88 37.31L49.31 37.14L48.75 37.01L48.21 36.91L47.67 36.85L47.14 36.82L46.61 36.82L46.08 36.86L45.54'
        ' 36.94L44.99 37.05L44.43 37.2L43.86 37.38L43.27 37.6L42.67 37.86L42.06 38.14L41.43 38.47L40.8 38.82L40.15 39.2L39.48 39.6L38.81 40.02L38.13 40.45L37.4'
        '4 40.89L36.73 41.34L36.02 41.79L35.3 42.24L35.06 42.38ZM15.06 61L28.17 61L31.93 44.06L31.51 44.26L30.71 44.58L29.9 44.87L29.07 45.12L28.24 45.33L27.39'
        ' 45.48L26.54 45.58L25.68 45.63L24.81 45.62L23.95 45.55L23.1 45.43L22.26 45.26L21.43 45.04L20.61 44.78L19.8 44.48L19.01 44.14L18.23 43.77L17.46 43.38L1'
        '6.71 42.97L15.97 42.53L15.24 42.09L14.52 41.64L13.81 41.19L13.11 40.74L12.42 40.3L12 40.04Z')


# ---------------------------------------------------------------- overhaul 6 W7: the overview and the three map pictures
SHOT_DIR = os.path.normpath(os.path.join(HERE, '..', 'out', 'shots'))       # tools/mv_shots.py shots <vmap> ../out/shots
SHOT_SLIDES = [('walls', 'THE WALLS', 'THE B COURT AND ITS GOPURAS: THE ROADS TO THE BRIDGE RUN BETWEEN THEM'),
               ('temple', 'TEMPLE D', 'THE PRASAT OVER ITS GALLERIES AND MOAT: THE FLAG STANDS IN THE INNER COURT'),
               ('waterfall', 'THE FALLS', 'WHERE THE SONG MUA ENTERS THE VALLEY, UNDER THE WEST WATER GATE')]


def slide_overview(F):
    """the whole play space, drawn from the generated map (make_radar.use_world): walls, temple D, the foot line, flags and bases"""
    upp = 12.6
    cx, cy = -100.0, 0.0                                       # the ring's middle in the safe area's middle
    v = R.View(cx - 800 * upp, cy + 540 * upp, upp, loading.W, loading.H)
    sat, _ = R.render_sat(v, ss=2, labels=True, grid=False, dim_outside=True, flag_badges=True, label_scale=1.25)
    a = np.asarray(sat.convert('RGB'), np.float32) / 255.0
    h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    a = a * np.array([1.04, 0.99, 0.90])
    r = np.hypot((xx - 800) / (w * 0.55), (yy - 540) / (h * 0.75))
    a *= np.clip(1.05 - 0.55 * r ** 2.0, 0.2, 1.05)[..., None]
    wx = v.x0 + (xx + 0.5) * upp; wy = v.y0 - (yy + 0.5) * upp            # beyond the terrain raster's square: fade to dark (no smear)
    e = np.maximum(np.abs(wx) - BOARD_EXT, np.abs(wy) - BOARD_EXT)
    a *= np.clip(1.0 - (e + 900.0) / 900.0, 0.08, 1.0)[..., None]
    im = Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8)).convert('RGBA')
    plate(im, (268, 134, 760, 246))
    d = ImageDraw.Draw(im)
    tracked(d, (296, 196), 'THE VALLEY', TITLE_F(44), CREAM + (255,), 0.04)
    tracked(d, (298, 228), 'FROM THE MAP AS BUILT', font(15), GREEN + (255,), 0.12)
    x0, y0 = 1030, 134                                         # the dark corner beyond the ring, clear of the firebase
    plate(im, (x0, y0, 1340, 354))
    d = ImageDraw.Draw(im)
    rows = [((236, 214, 150), 'dash', 'FOOT LINE: RUINED WALLS'), ((150, 146, 130), 'box', 'RING WALL, COURTS, TEMPLE'),
            ((210, 210, 210), 'disc', 'FLAGS A - E'), (R.CT_COL, 'ring', 'US FIREBASE'), (R.T_COL, 'ring', 'PAVN CAMP')]
    y = y0 + 34
    for col, kind, txt in rows:
        if kind == 'dash':
            for k in range(3): d.line([(x0 + 24 + k * 12, y), (x0 + 31 + k * 12, y)], fill=col + (255,), width=3)
        elif kind == 'box': d.rectangle((x0 + 24, y - 7, x0 + 56, y + 7), fill=col + (255,), outline=(40, 38, 34, 255))
        elif kind == 'disc': d.ellipse((x0 + 31, y - 9, x0 + 49, y + 9), fill=(24, 26, 22, 255), outline=col + (255,), width=2)
        else: d.ellipse((x0 + 30, y - 10, x0 + 50, y + 10), outline=col + (255,), width=3)
        d.text((x0 + 72, y), txt, font=REG_F(17), fill=BODY + (255,), anchor='lm'); y += 34
    d.text((x0 + 24, y + 2), 'Beyond the foot line: helicopters only.', font=REG_F(15), fill=DIM + (255,), anchor='lm')
    return im.convert('RGB')


def slide_shot(name, title, sub):
    """a GPU picture of the map (tools/mv_shots.py) with a caption plate inside the safe area"""
    p = os.path.join(SHOT_DIR, 'shot_%s.png' % name)
    if not os.path.exists(p):
        raise SystemExit('render_board: %s is missing: run python tools/mv_shots.py shots out/addon/maps/mg_monsoon.vmap out/shots first' % p)
    im = loading.cover(Image.open(p)).convert('RGB')
    a = np.asarray(im, np.float32) / 255.0
    h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - 900) / (w * 0.62), (yy - 520) / (h * 0.72))
    a *= np.clip(1.06 - 0.42 * r ** 2.2, 0.35, 1.06)[..., None]
    g = np.random.RandomState(7).normal(0, 0.012, a.shape[:2])[..., None]      # a little film grain
    im = Image.fromarray(((a + g).clip(0, 1) * 255).astype(np.uint8)).convert('RGBA')
    tw = TITLE_F(46).getlength(title) + 70; sw = font(16).getlength(sub) * 1.12 + 70
    title_plate(im, (268, 812, 268 + max(tw, sw), 936), title, sub, size=46)
    return im.convert('RGB')


def slides(out):
    # overhaul 6 W7: 8 slides; the map pictures sit between the rules so a short load still shows both (tools/mv_hud.py SLIDES = 8)
    # (WARFARE identity) warfare/slides_monsoon.py lays its sheets over the slide_* pictures here and reads the same facts()
    from warfare import slides_monsoon as WS
    raw = os.path.join(HERE, '..', 'out', 'slides', 'sheets')
    for name, _, _ in SHOT_SLIDES:
        if not os.path.exists(os.path.join(SHOT_DIR, 'shot_%s.png' % name)): raise SystemExit('render_board: shot_%s.png is missing in %s: run python tools/mv_shots.py shots out/addon/maps/mg_monsoon.vmap out/shots first' % (name, SHOT_DIR))
    WS.main(HERE, raw, None, ['round', 'overview', 'walls', 'classes', 'temple', 'flying', 'waterfall', 'ground'])
    ims = [Image.open(os.path.join(raw, MAP + ('_%d' % n if n else '') + '.png')).convert('RGB') for n in range(8)]
    names = loading.write_slides(out, MAP, ims, css_check='--css-check' in sys.argv)
    od = os.path.join(HERE, '..', 'out', 'slides'); os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):                                     # no stale overlay previews from a longer set
        if f.startswith(MAP) and f.endswith('.png'): os.remove(os.path.join(od, f))
    for n, im in zip(names, ims):
        loading.cs2_overlay(im).save(os.path.join(od, n.replace('.png', '_cs2.png')))
        im.save(os.path.join(od, n))
    p = loading.write_icon(out, MAP, ICON)
    print('loading screen: %d slides (%s), icon %s' % (len(names), ' '.join(names), p))


# ---------------------------------------------------------------- Workshop pictures (key art; no converted model art in them)
def heli_plan(S, heading, blur_rotor=True):
    """a gunship seen from above, drawn from simple shapes (our own silhouette, nose toward `heading` degrees, 0 = right, + = clockwise).
    Returns an RGBA square of S px: the airframe dark, the rotor a translucent disc with four blades."""
    k = 4; N = S * k
    lay = Image.new('RGBA', (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    def P(x, y): return (N / 2 + x * N, N / 2 + y * N)
    body = (18, 22, 18, 255)
    d.ellipse([P(-0.06, -0.052), P(0.40, 0.052)], fill=body)                                   # fuselage
    d.ellipse([P(0.20, -0.040), P(0.44, 0.040)], fill=body)                                    # nose / front seat
    for s_ in (-1, 1):
        d.ellipse([P(-0.07, s_ * 0.045 - 0.030), P(0.13, s_ * 0.045 + 0.030)], fill=body)      # engines
        y0, y1 = sorted((s_ * 0.035, s_ * 0.175))
        d.rectangle([P(0.0, y0), P(0.07, y1)], fill=body)                                       # stub wing
        for yy in (0.12, 0.165):
            y0, y1 = sorted((s_ * (yy - 0.018), s_ * (yy + 0.018)))
            d.rounded_rectangle([P(-0.025, y0), P(0.105, y1)], 6, fill=body)                   # pods
    d.polygon([P(-0.05, -0.034), P(-0.52, -0.014), P(-0.52, 0.014), P(-0.05, 0.034)], fill=body)    # tail boom
    d.rectangle([P(-0.48, -0.085), P(-0.43, 0.085)], fill=body)                                 # stabiliser
    d.rectangle([P(-0.585, 0.022), P(-0.46, 0.034)], fill=body)                                 # tail rotor edge-on
    d.ellipse([P(-0.02, -0.022), P(0.13, 0.022)], fill=(36, 42, 36, 255))                       # mast fairing
    rot = Image.new('RGBA', (N, N), (0, 0, 0, 0)); dr = ImageDraw.Draw(rot)
    rc = P(0.06, 0.0); R_ = 0.47 * N
    if blur_rotor: dr.ellipse([rc[0] - R_, rc[1] - R_, rc[0] + R_, rc[1] + R_], fill=(18, 22, 18, 70))
    for a in (24, 114, 204, 294):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a)); wb = 0.014 * N
        dr.polygon([(rc[0] - sa * wb, rc[1] + ca * wb), (rc[0] + ca * R_ - sa * wb, rc[1] + sa * R_ + ca * wb),
                    (rc[0] + ca * R_ + sa * wb, rc[1] + sa * R_ - ca * wb), (rc[0] + sa * wb, rc[1] - ca * wb)], fill=(18, 22, 18, 215))
    dr.ellipse([rc[0] - 0.03 * N, rc[1] - 0.03 * N, rc[0] + 0.03 * N, rc[1] + 0.03 * N], fill=body)
    lay.alpha_composite(rot)
    lay = lay.rotate(-heading, resample=Image.BICUBIC)
    return lay.resize((S, S), Image.LANCZOS)


def put_heli(im, xy, S, heading, alt=0.16):
    """the silhouette with its ground shadow (offset down-right, softer and lighter as it flies higher)"""
    hl = heli_plan(S, heading)
    a = np.asarray(hl).copy(); a[..., :3] = 0; a[..., 3] = (a[..., 3] * 0.55).astype(np.uint8)
    sh = Image.fromarray(a).filter(ImageFilter.GaussianBlur(S * 0.012))
    x, y = int(xy[0] - S / 2), int(xy[1] - S / 2)
    im.alpha_composite(sh, (x + int(S * alt * 0.8), y + int(S * alt)))
    im.alpha_composite(hl, (x, y))


def workshop():
    """out/workshop/mg_monsoon_preview.jpg (1920 x 1080) and mg_monsoon_thumb.jpg (1080 x 1080), each through loading.py workshop
    (cover, shade, JPEG under 1 MB). The source PNGs stay next to them."""
    import subprocess
    od = os.path.join(HERE, '..', 'out', 'workshop'); os.makedirs(od, exist_ok=True)
    B = dict((l, c) for l, n, c in LY.FLAGS)
    # preview: the operations map, two gunships crossing it, the title plate in the unshaded middle band
    v = full_view()
    im = table_light(R.render_topo(v, ss=1, label_scale=1.7, grid_labels=False, age=1.0), cx=0.5, cy=0.5, strength=0.55)
    im = darken(im, 0.9); px = v.px
    blue, red = (38, 84, 190), (190, 44, 34)
    grease(im, [px(*LY.pol(LY.CT_BASE, 900, 120)), px(3050, -900), px(2900, 200), px(B['d'][0] + 60, B['d'][1] - 430)], blue, 10)
    grease(im, [px(*LY.pol(LY.T_BASE, 800, -20)), px(-2300, 2800), px(-1300, 2650), px(B['c'][0] - 430, B['c'][1] + 30)], red, 10)
    put_heli(im, (1500, 300), 720, -150, alt=0.20)
    put_heli(im, (1730, 830), 300, -140, alt=0.12)
    # (overhaul 6 final fix) the plate sat over the middle band, on flag B and the bridge (moved in integration): it now sits in the
    # bottom-left corner, under flag A's ring and left of flag E's, over the paddies' south edge
    plate(im, (40, 850, 940, 1062))
    d = ImageDraw.Draw(im)
    tracked(d, (76, 898), 'SONG MUA VALLEY  /  1968', font(24), KHAKI + (255,), 0.22)
    tracked(d, (72, 1000), 'MONSOON VALLEY', TITLE_F(92), CREAM + (255,), 0.02)
    d.line([(76, 1016), (904, 1016)], fill=KHAKI + (150,), width=2)
    tracked(d, (76, 1046), 'CONQUEST  /  5 FLAGS  /  SIMULATED HELICOPTERS  /  GUIDED MISSILES', font(19), GREEN + (255,), 0.08)
    src = os.path.join(od, 'mg_monsoon_preview_src.png'); im.convert('RGB').save(src)
    # thumbnail: the middle of the valley, one big gunship, the title stacked large (readable at 200 px)
    upp = 9.0
    v = R.View(B['b'][0] - 540 * upp, B['b'][1] + 540 * upp, upp, 1080, 1080)
    th = table_light(R.render_topo(v, ss=1, label_scale=2.0, grid_labels=False, age=1.0), cx=0.5, cy=0.45, strength=0.55)
    th = darken(th, 0.88)
    put_heli(th, (700, 245), 520, -150, alt=0.18)
    # (final fix) the thumbnail is centred on flag B: the plate goes to the bottom so B and the bridge show
    plate(th, (80, 760, 1000, 1050))
    d = ImageDraw.Draw(th)
    tracked(d, (540, 910), 'MONSOON', TITLE_F(150), CREAM + (255,), 0.04, 'm')
    tracked(d, (540, 1025), 'VALLEY  1968', TITLE_F(96), (226, 206, 150, 255), 0.10, 'm')
    tsrc = os.path.join(od, 'mg_monsoon_thumb_src.png'); th.convert('RGB').save(tsrc)
    lp = os.path.join(HERE, 'loading.py')
    for s_, o, wh in ((src, 'mg_monsoon_preview.jpg', '1920x1080'), (tsrc, 'mg_monsoon_thumb.jpg', '1080x1080')):
        subprocess.check_call([sys.executable, lp, 'workshop', s_, os.path.join(od, o), wh])


def workshop_art():
    """the finished Workshop pictures: workshop()'s views with the WARFARE title on steel"""
    from warfare import slides_monsoon as WS
    WS.main(HERE, os.path.join(HERE, '..', 'out', 'workshop'), None, ['workshop'])


def main(argv):
    args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1] == '--vmap')]
    out = args[0] if args else os.path.join(HERE, '..', 'out', 'addon')
    if '--workshop-only' in argv: workshop_art(); return
    # overhaul 6 W7: the pictures draw the generated map's walls, buildings and trees (make_radar.use_world)
    vm = argv[argv.index('--vmap') + 1] if '--vmap' in argv else os.path.join(out, 'maps', MAP + '.vmap')
    if not R.use_world(vm): print('render_board: no generated map at %s: stand-ins from layout.py' % vm)
    if '--no-board' not in argv: board(out)
    if '--no-slides' not in argv: slides(out)
    if '--workshop' in argv: workshop_art()


if __name__ == '__main__':
    main(sys.argv[1:])
