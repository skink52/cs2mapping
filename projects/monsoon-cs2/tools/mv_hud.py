"""mg_monsoon HUD (custom_hud_layout mv_hud): panorama/layout/custom_game/mg_monsoon.xml + styles .css + pictures in
panorama/images/custom_game/mv/, and out/hud.json for the script build.

usage: mv_hud.py [<addon content out>] [--no-art] [--no-check]          default ../out/addon
  --no-art     keep the pictures already there (layout / css work only)
  --no-check   skip the hud_check.py gate (it runs over out/hud_states.json and draws out/hud/hud_<state>.png)

Every panel id, class and swap group is the one in docs/SCRIPT.md "HUD contract" (the table is parsed here and the build
fails on a missing id, a class with no css rule, or an id the contract does not list). Static art has no id.
Overhaul 2's rows live in docs/HUD.md (HUD-O2-BEGIN / -END): built and checked the same way, but listed in out/hud.json "ids" only
once SCRIPT.md has them too (until then "ids_pending"; test/mock.mjs reads its contract from SCRIPT.md alone).
Layout rules: docs/creation/hud.md (fixed sizes pinned from the top, show / hide by opacity, positions by transform classes,
clear of CS2's own HUD zones). Design notes and the state list: docs/HUD.md.
"""
import os, re, sys, json, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import panorama
from panorama import P, px

NAME = 'mg_monsoon'
IMG = 'file://{images}/custom_game/mv/'
FONT = 'Stratum2, "Stratum2 Bold", Arial'
SLIDES = 8                               # loading slides the css preloads (render_board.py draws 8: mg_monsoon.png, _1 .. _7; overhaul 6 W7)
# ---- numbers shared with the script (docs/SCRIPT.md) and render_board.py
BOARD_EXT, BOARD_STEPS, BOARD_PX = 6400, 160, 640
STEP = BOARD_PX / BOARD_STEPS            # 4 px per reticle step
MK = 64                                  # every board marker is a 64 px square, its art centred
CEP_STEP, CEP_N = 60.0, 9                # cepN radius = (N + 1) * 60 world units
G = 148                                  # gauge size
AI_SCALE, AI_PPD = 2.6, 3.4              # horizon card: drawn 2.6 x the window, 3.4 px per degree of pitch
TAPE_STEP, TAPE_WIN, TAPE_H = 12, 300, 36  # heading tape: px per 5 degrees, window
# ---- palette
INK = (14, 18, 12); OLIVE = (22, 27, 18); KEY = (196, 186, 150); CREAM = (236, 226, 192); AMBER = (240, 176, 84)
GREEN = (132, 214, 150); PHOS = (156, 240, 168); RED = (230, 72, 54); TCOL = (234, 190, 84); CTCOL = (104, 163, 229); GREY = (150, 154, 140)
FEED_GOOD = (150, 226, 140); FEED_BAD = (240, 112, 84)
# ---- box sizes used by both the art and the layout
INFO_W, ST_W, GUN_H = 360, 360, 104
BRIEF_H, HELP_W, HELP_H = 120, 380, 236                     # briefing card; the !help / !controls popup (right column, as mv_info)
BRIEF_Y, BRIEF_W = 476, 640                                 # overhaul 4: under the centre band (announce 336-468), above y 600 (4:3 chat)
TAG_W, TAG_H = 300, 30                                      # overhaul 4: the one-line class tag (was the 360 x 136 status box)
ANN_W, ANN_H, ANN_Y = 640, 132, 336                         # announcement (captures, phases, last tickets); o4: 640 clears the help popup on 4:3
END_W, END_H, END_Y = 700, 430, 216                         # win screen
FEED_W, FEED_H, FEED_Y, FEED_DY = 460, 26, 198, 28          # event feed: 3 lines under CS2's kill feed (which ends ~y 190)
# objective strip (overhaul 1, DoD style): 580 wide (inside W/2 +-290: clear of the kill feed on 4:3), tickets either side, five 60 px
# badges in 74 px cells with name + state tag under them, the phase / clock tab under the strip, the big capture ring under that
OBJ_W, OBJ_Y, OBJ_BAR, OBJ_CELL, OBJ_X0 = 580, 72, 104, 74, 104
OBJ_TAB_Y, OBJ_CAP_Y = 100, 140
OBJ_H = OBJ_CAP_Y + 116                                     # 256: bar 0-104, tab 100-130, capture ring box 140-256
# shared sight grid (heli pilot, heli gunner, emplaced guns): one projector in 70_hud.js drawSight, one set of grid rules here.
# FOCAL px per unit of view tangent at 1080 high (CS2's 90 degrees across 4:3, as mg_trenchwarfare / IRONFRAME); STEP px a grid step;
# column classes x0..x(2NX-1) and row classes y0..y(2NY) REUSE the board's x / y class names (no new names: CS2 keeps a table of
# ~1024 class names per layout). Must match src/02_cfg_hud.js CONFIG.HUDCFG.SIGHT (checked in main()).
SIGHT = dict(FOCAL=720, STEP=12, NX=80, NY=45, EDGE_X=680, EDGE_Y=372)   # EDGE_X: inside a 4:3 screen (1440 x 1080: half 720), fix pass 16 Dec
SB = 96                                                     # every sight mark is a 96 px square, its art centred
HMD_PPD = SIGHT['FOCAL'] * math.pi / 180.0                  # pitch ladder px per degree (conformal at FOCAL)
HMD_W = 1000                                                # pilot symbology: a centred 1000 px column (fits 4:3: 220-1220 of 1440)
HUDG = (128, 255, 150)                                      # helmet sight phosphor
HMD_PITCH, HMD_ROLL_STEPS = 35, 144                          # ladder y0..y70 (+-35 degrees, 1 a step); roll x0..x143 = -180..+177.5 degrees, x72 level
HMD_BANK_R = 210                                             # bank scale radius about the screen centre (px at 1080 high)
BOARD_Y = 208
PIPS = ('gun', 'rkt', 'fpm', 'bore')
# overhaul 2 (16 Dec 2026, playtest feedback 6 / 7 / heli missiles):
# class popup: bottom centre, under the toast (680-732) and above CS2's money / health row (y 1000): 700 x 252 at y 740 (ends 992).
#   6 lines of CLS_CHARS at 20 px (overhaul 6 S3: 4 classes use 4; 6 kept so a longer list or a note still fits), a 24 px title, a footer. 700 wide: x 610-1310 at 1920, 370-1070 at
#   4:3 (there it crosses the chat box only while someone types, like the toast and the dash). classPopup cuts longer lines.
CLS_W, CLS_H, CLS_Y, CLS_LINES, CLS_CHARS = 700, 252, 740, 6, 56
CLS_LY, CLS_DY = 52, 27                                     # first line's top, line pitch
# missile seeker cue (missileState): the seeker / lock mark is a fifth sight mark 'msl' on the shared grid (an edge arrow off screen),
# and a tone box over the crosshair: MSL_Y (y 446-476: under the warning lamps 292-322, over the crosshair 504-576, clear of the prompt 612)
MSL_Y, MSL_W, MSL_H = 446, 236, 30
# the aid station indicator (aidState): left column under the requisition row (480-530), above the chat (600)
FLAGS = [('a', 'PADDIES'), ('b', 'BRIDGE'), ('c', 'VILLAGE'), ('d', 'TEMPLE'), ('e', 'CRASH SITE')]
FB = ['C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf']


def HEXC(c):
    return '#%02x%02x%02x' % tuple(c)


def font(size, weight='Bold'):
    for p in FB:
        if os.path.exists(p):
            f = ImageFont.truetype(p, max(4, int(round(size))))
            try: f.set_variation_by_name(weight)
            except Exception: pass
            return f
    return ImageFont.load_default()


# ================================================================ drawing helpers (everything drawn 3x and scaled down)
SS = 3


class Art:
    """a w x h picture (display px) drawn at k x SS and saved at k x (k = 2: crisp when Panorama scales to 1440p / 4K)"""

    def __init__(self, w, h, k=2):
        self.w, self.h, self.k = w, h, k
        self.s = k * SS
        self.im = Image.new('RGBA', (int(w * self.s), int(h * self.s)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def S(self, *v):
        return [x * self.s for x in v]

    def _w(self, kw):
        if 'width' in kw: kw['width'] = max(1, int(round(kw['width'] * self.s)))
        return kw

    def rect(self, x0, y0, x1, y1, r=0, **kw):
        kw = self._w(kw)
        if r: self.d.rounded_rectangle(self.S(x0, y0, x1, y1), r * self.s, **kw)
        else: self.d.rectangle(self.S(x0, y0, x1, y1), **kw)

    def line(self, pts, fill, width=1):
        self.d.line([(x * self.s, y * self.s) for x, y in pts], fill=fill, width=max(1, int(round(width * self.s))), joint='curve')

    def poly(self, pts, **kw):
        self.d.polygon([(x * self.s, y * self.s) for x, y in pts], **self._w(kw))

    def circ(self, cx, cy, r, **kw):
        self.d.ellipse(self.S(cx - r, cy - r, cx + r, cy + r), **self._w(kw))

    def arc(self, cx, cy, r, a0, a1, fill, width):
        """a0, a1 in degrees clockwise from the top"""
        self.d.arc(self.S(cx - r, cy - r, cx + r, cy + r), a0 - 90, a1 - 90, fill=fill, width=max(1, int(round(width * self.s))))

    def text(self, x, y, s, size, fill, anchor='ls', track=0.0, weight='Bold', shadow=False):
        f = font(size * self.s, weight)
        ws = [f.getlength(c) for c in s]; sp = size * self.s * track
        W = sum(ws) + sp * (len(s) - 1)
        x0 = x * self.s - (W / 2 if anchor[0] == 'm' else W if anchor[0] == 'r' else 0)
        for c, w in zip(s, ws):
            if shadow: self.d.text((x0 + self.s, y * self.s + self.s), c, font=f, fill=(0, 0, 0, 200), anchor='l' + anchor[1])
            self.d.text((x0, y * self.s), c, font=f, fill=fill, anchor='l' + anchor[1]); x0 += w + sp
        return W / self.s

    def glow(self, radius=2.0, strength=0.8, color=None):
        """adds a soft halo of what is drawn so far (phosphor / lamp bloom)"""
        b = self.im.filter(ImageFilter.GaussianBlur(radius * self.s))
        if color is not None:
            al = b.getchannel('A'); b = Image.new('RGBA', b.size, tuple(color) + (0,)); b.putalpha(al)
        b.putalpha(b.getchannel('A').point(lambda v: int(min(255, v * strength))))
        self.im = Image.alpha_composite(b, self.im); self.d = ImageDraw.Draw(self.im)

    def paste(self, other):
        self.im = Image.alpha_composite(self.im, other.im); self.d = ImageDraw.Draw(self.im)

    def out(self):
        return self.im.resize((int(self.w * self.k), int(self.h * self.k)), Image.LANCZOS)

    def save(self, d, name):
        self.out().save(os.path.join(d, name + '.png'), optimize=True)


def noise_img(w, h, seed, blur=0.0, amp=1.0):
    n = np.random.RandomState(seed).rand(h, w).astype(np.float32)
    im = Image.fromarray((n * 255).astype(np.uint8))
    if blur: im = im.filter(ImageFilter.GaussianBlur(blur))
    return (np.asarray(im, np.float32) / 255.0 - 0.5) * amp


def lerp3(c0, c1, t):
    return tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))


def plate(w, h, head=0, title=None, accent=KEY, alpha=222, sub=None, tick=True, seed=1):
    """the HUD's panel: dark olive glass, a fine keyline, corner ticks, an optional header band with a stencil title"""
    a = Art(w, h)
    a.rect(0, 0, w, h, 5, fill=OLIVE + (alpha,))
    if head:
        hc = (10, 13, 9, min(255, alpha + 20))
        a.rect(0, 0, w, head, 5, fill=hc); a.rect(0, head - 6, w, head, fill=hc)
        a.line([(0, head), (w, head)], accent + (150,), 1)
        a.rect(10, head / 2 - 5, 14, head / 2 + 5, fill=accent + (255,))
        if title: a.text(22, head / 2 + 0.5, title, min(16, head * 0.5), accent + (255,), 'lm', 0.16)
        if sub: a.text(w - 12, head / 2 + 0.5, sub, min(12, head * 0.36), GREY + (230,), 'rm', 0.12, 'Regular')
    a.rect(3, 3, w - 3, h - 3, 3, outline=KEY + (70,), width=1)
    if tick:
        for (cx, cy, sx, sy) in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
            a.line([(cx + sx * 3, cy + sy * 16), (cx + sx * 3, cy + sy * 3), (cx + sx * 16, cy + sy * 3)], accent + (255,), 1.6)
    im = np.asarray(a.im, np.float32)                       # glass grain + a faint top light
    n = noise_img(im.shape[1], im.shape[0], seed, 0.6, 14.0)
    yy = np.linspace(1, 0, im.shape[0])[:, None]
    im[..., :3] = np.clip(im[..., :3] + n[..., None] + 10 * yy[..., None] ** 3, 0, 255)
    a.im = Image.fromarray(im.astype(np.uint8)); a.d = ImageDraw.Draw(a.im)
    return a


def seg_track(a, x, y, n, sw, sh, gap=2, col=(0, 0, 0, 150), edge=KEY + (90,)):
    for i in range(n):
        a.rect(x + i * sw, y, x + i * sw + sw - gap, y + sh, fill=col, outline=edge, width=0.6)


def seg_fill(n, sw, sh, cols, gap=2):
    """n lit segments; cols(i) -> colour"""
    a = Art(n * sw, sh)
    for i in range(n):
        c = cols(i)
        a.rect(i * sw, 0, i * sw + sw - gap, sh, fill=tuple(c) + (255,))
        a.rect(i * sw, 0, i * sw + sw - gap, sh * 0.4, fill=tuple(min(255, int(v * 1.25 + 20)) for v in c) + (255,))
    return a


def frames(D, art, name, steps, from_right=False):
    """one picture per bar step (`<name>_<k>`, k = 0..steps): the full bar `art` cut to k / steps of its width, from the left
    (or the right). Bars switch pictures instead of sliding a fill inside a clipping track: nothing hangs out of its box,
    no reliance on overflow clip, and hud_check.py draws exactly what Panorama will."""
    full = art.out(); W, H = full.size
    for k in range(steps + 1):
        f = Image.new('RGBA', (W, H), (0, 0, 0, 0)); w = int(round(W * k / float(steps)))
        if w:
            box = (W - w, 0, W, H) if from_right else (0, 0, w, H)
            f.paste(full.crop(box), box[:2])
        f.save(os.path.join(D, '%s_%d.png' % (name, k)), optimize=True)


def put(a, other, x, y):
    """composite Art `other` into Art `a` with its top left at (x, y) display px"""
    a.im.alpha_composite(other.im, (int(round(x * a.s)), int(round(y * a.s)))); a.d = ImageDraw.Draw(a.im)


def frames_v(D, art, name, steps):
    """as frames(), for a vertical bar that fills from the bottom"""
    full = art.out(); W, H = full.size
    for k in range(steps + 1):
        f = Image.new('RGBA', (W, H), (0, 0, 0, 0)); h = int(round(H * k / float(steps)))
        if h: f.paste(full.crop((0, H - h, W, H)), (0, H - h))
        f.save(os.path.join(D, '%s_%d.png' % (name, k)), optimize=True)


def halo(a, radius=2.0, alpha=160):
    """a dark halo under what is drawn so far: phosphor symbology stays readable over a bright sky or a sunlit paddy"""
    al = a.im.getchannel('A').filter(ImageFilter.GaussianBlur(radius * a.s)).point(lambda v: min(255, int(v * 2.4)) * alpha // 255)
    b = Image.new('RGBA', a.im.size, (0, 0, 0, 0)); b.putalpha(al)
    a.im = Image.alpha_composite(b, a.im); a.d = ImageDraw.Draw(a.im)


def star_pts(cx, cy, R, r, n=5, rot=0.0):
    """points of an n-pointed star, the first point straight up (rot degrees clockwise)"""
    pts = []
    for k in range(2 * n):
        q = math.radians(rot + k * 180.0 / n); rr = R if k % 2 == 0 else r
        pts.append((cx + rr * math.sin(q), cy - rr * math.cos(q)))
    return pts


# ---- geometry shared by the art and the layout
GX = [44, 204, 364, 524]; GY = 44                 # gauges on the dash: ASI, horizon, ALT, VSI
HPX, RTBX, RKX = 200, 440, 532                    # top strip of the dash
BW, BH = 900, 772                                 # board panel
MX, MY = 12, 52                                   # map inside the board panel
SX = MX + BOARD_PX + 12                           # side column x (224 wide)
FY = MY + BOARD_PX + 12                           # footer y
LAMPS = [('idle', 'STANDBY', (170, 174, 150), 0, 0), ('laying', 'LAYING', AMBER, 116, 0), ('laid', 'LAID', (120, 226, 140), 0, 40),
         ('disabled', 'DISABLED', RED, 116, 40)]


# ================================================================ pictures
def art_common(D):
    # overhaul 4: a compact card (class, weapon, picker hint on the left; countdown well and deploy point on the right)
    a = plate(BRIEF_W, BRIEF_H, 0, None, AMBER, 214)
    a.rect(0, 0, 5, BRIEF_H, 0, fill=AMBER + (255,))
    a.rect(346, 8, BRIEF_W - 12, 52, 3, fill=(40, 26, 8, 150), outline=AMBER + (210,), width=1.4)       # the countdown well
    a.line([(18, 84), (330, 84)], KEY + (60,), 1)
    a.save(D, 'pl_brief')
    plate(INFO_W, 330, 44, None, GREEN).save(D, 'pl_info')
    a = Art(640, 100)
    a.rect(0, 0, 640, 100, 0, fill=(8, 10, 7, 170))
    im = np.asarray(a.im, np.float32).copy(); xx = np.linspace(-1, 1, im.shape[1])[None, :]
    im[..., 3] *= np.clip(1.25 - xx ** 2 * 1.25, 0, 1)                      # fades out to both sides
    a.im = Image.fromarray(im.astype(np.uint8)); a.d = ImageDraw.Draw(a.im)
    a.line([(120, 4), (520, 4)], AMBER + (230,), 1.6); a.line([(120, 96), (520, 96)], AMBER + (230,), 1.6)
    for x in (120, 520):
        for y in (4, 96): a.poly([(x, y - 4), (x + 5, y), (x, y + 4), (x - 5, y)], fill=AMBER + (255,))
    a.save(D, 'pl_banner')
    plate(560, 52, 0, None, AMBER, 200).save(D, 'pl_toast')
    plate(480, 46, 0, None, KEY, 190).save(D, 'pl_prompt')
    a = plate(TAG_W, TAG_H, 0, None, AMBER, 190, tick=False)          # overhaul 4: the class tag, one line
    a.rect(0, 0, 4, TAG_H, 0, fill=AMBER + (255,))
    a.save(D, 'pl_status')
    a = plate(320, 42, 0, None, AMBER, 200, tick=False)
    a.rect(30, 27, 290, 35, 0, fill=(0, 0, 0, 170), outline=KEY + (110,), width=0.6)
    a.save(D, 'pl_hold')
    # (overhaul 4: the requisition row and its pictures are gone; the points show on the armory card only)
    f = Art(260, 8)
    f.rect(0, 0, 260, 8, fill=AMBER + (255,)); f.rect(0, 0, 260, 3, fill=(255, 214, 140, 255))
    for i in range(1, 20): f.rect(i * 13 - 0.5, 0, i * 13 + 0.5, 8, fill=(40, 30, 10, 255))
    frames(D, f, 'hold', 20)
    a = plate(300, GUN_H, 0, None, AMBER, 210)                # name, belt read-out, rule, heat meter
    a.line([(18, 64), (282, 64)], KEY + (60,), 1)
    a.text(18, 79.5, 'HEAT', 11, GREY + (255,), 'lm', 0.2)
    seg_track(a, 64, 72, 10, 22, 14)
    a.text(64, 96, 'COOL', 8.5, GREEN + (200,), 'lm', 0.2, 'Regular'); a.text(282, 96, 'LOCKOUT', 8.5, RED + (220,), 'rm', 0.2, 'Regular')
    a.save(D, 'pl_gun')
    frames(D, seg_fill(10, 22, 14, lambda i: lerp3((240, 200, 90), (236, 60, 40), (i - 3) / 6.0) if i > 3 else lerp3((132, 214, 150), (240, 200, 90), i / 3.0)), 'heat', 10)
    a = Art(300, GUN_H)
    a.rect(0, 0, 300, GUN_H, 5, fill=(120, 14, 8, 70), outline=RED + (255,), width=2)
    a.rect(176, 38, 288, 60, 3, fill=RED + (240,)); a.text(232, 49.5, 'OVERHEAT', 13, (20, 6, 4, 255), 'mm', 0.12)
    a.save(D, 'gun_hot')
    for tone, col in (('n', KEY), ('good', FEED_GOOD), ('bad', FEED_BAD)):   # event feed line: a dark band fading out to the left
        a = Art(FEED_W, FEED_H)
        im = np.zeros((int(FEED_H * a.s), int(FEED_W * a.s), 4), np.float32)
        xx = np.linspace(0, 1, im.shape[1])[None, :]
        im[..., 0:3] = (8, 10, 7); im[..., 3] = np.clip(xx / 0.5, 0, 1) ** 1.3 * 190
        a.im = Image.fromarray(im.astype(np.uint8), 'RGBA'); a.d = ImageDraw.Draw(a.im)
        a.rect(FEED_W - 4, 3, FEED_W, FEED_H - 3, 0, fill=col + (255,))
        a.save(D, 'feed_' + tone)


def art_objective(D):
    """the DoD-style objective strip: plate with both ticket wells and the phase / clock tab, flag badges (owner disc, letter,
    capture ring per team in 10 steps, contested / here rings), name tags, and the big capture ring shown while standing at a flag"""
    W, Hb = OBJ_W, OBJ_BAR
    a = Art(W, OBJ_TAB_Y + 30)
    put(a, plate(220, 30, 0, None, KEY, 220, tick=False, seed=3), (W - 220) / 2, OBJ_TAB_Y)      # the clock tab under the strip
    put(a, plate(W, Hb, 0, None, KEY, 214), 0, 0)
    a.rect((W - 220) / 2 + 4, Hb - 6, (W + 220) / 2 - 4, Hb + 2, 0, fill=OLIVE + (220,))           # tab and strip read as one piece
    for x0, col, nm in ((8, TCOL, 'PAVN'), (W - 100, CTCOL, 'US')):
        a.rect(x0, 6, x0 + 92, 92, 3, fill=(0, 0, 0, 90), outline=col + (120,), width=0.8)
        a.rect(x0, 6, x0 + 92, 20, 3, fill=lerp3(col, (0, 0, 0), 0.55) + (230,))
        a.text(x0 + 46, 13.5, nm, 11, col + (255,), 'mm', 0.22)
        a.rect(x0 + 4, 62, x0 + 88, 70, 0, fill=(0, 0, 0, 170), outline=col + (130,), width=0.6)
        a.text(x0 + 46, 82, 'TICKETS', 8.5, GREY + (230,), 'mm', 0.24, 'Regular')
    for i in range(1, 5):                                                    # hairlines between the badge cells
        x = OBJ_X0 + i * OBJ_CELL
        a.line([(x, 10), (x, 94)], KEY + (40,), 1)
    a.save(D, 'pl_obj')
    for nm, col in (('t', TCOL), ('ct', CTCOL)):              # ticket bars drain towards the flags
        f = Art(84, 8)
        for i in range(14): f.rect(i * 6, 0, i * 6 + 5.0, 8, fill=col + (255,)); f.rect(i * 6, 0, i * 6 + 5.0, 3, fill=lerp3(col, (255, 255, 255), 0.35) + (255,))
        frames(D, f, 'tk_' + nm, 20, from_right=(nm == 'ct'))
    m = Art(92, 12)                                            # "your side" caret under a ticket well
    m.poly([(46, 1), (52, 8), (40, 8)], fill=CREAM + (255,)); m.text(60, 6, 'YOU', 8, CREAM + (255,), 'lm', 0.2); m.glow(1.2, 0.6)
    m.save(D, 'obj_me')
    # badges: 60 px. Disc in the owner's colour, the letter on top, the capture ring round it in the capturing side's colour
    for nm, col in (('n', (128, 132, 120)), ('t', TCOL), ('ct', CTCOL)):
        b = Art(60, 60)
        b.circ(30, 30, 29, fill=(8, 10, 7, 235))
        b.circ(30, 30, 23, fill=(lerp3(col, (0, 0, 0), 0.55) if nm != 'n' else (34, 38, 30)) + (255,), outline=col + (255,), width=2.6 if nm != 'n' else 1.6)
        b.save(D, 'fb_' + nm)
    for nm, col in (('t', TCOL), ('ct', CTCOL)):
        for k in range(1, 11):
            r = Art(60, 60)
            g = Art(60, 60); g.arc(30, 30, 27, 0, k * 36, col + (255,), 4.6); g.glow(1.6, 0.9); r.paste(g)
            r.save(D, 'fr_%s_%d' % (nm, k))
    r = Art(60, 60)
    for t in range(10): r.arc(30, 30, 27, t * 36 + 2, t * 36 + 34, (0, 0, 0, 150), 4.6)
    r.save(D, 'fr_track')
    w = Art(60, 60)
    for k in range(12): w.arc(30, 30, 28, k * 30, k * 30 + 16, RED + (255,), 3.6)
    w.glow(1.5, 0.9); w.save(D, 'fr_warn')
    hh = Art(60, 60); hh.circ(30, 30, 29, outline=CREAM + (255,), width=1.8); hh.glow(2.0, 0.9); hh.save(D, 'fr_here')
    for l, name in FLAGS:
        b = Art(60, 60); b.text(30, 31, l.upper(), 28, CREAM + (255,), 'mm', shadow=True); b.save(D, 'fl_l_' + l)
        c = Art(OBJ_CELL, 14); c.text(OBJ_CELL / 2, 7.5, name, 9.5 if len(name) > 8 else 10.5, CREAM + (235,), 'mm', 0.14); c.save(D, 'fn_' + l)
        k = Art(84, 84); k.circ(42, 42, 27, fill=(8, 10, 7, 225)); k.text(42, 43.5, l.upper(), 38, CREAM + (255,), 'mm'); k.save(D, 'cap_core_' + l)
        c = Art(160, 24)
        c.rect(0, 0, 160, 24, 3, fill=(8, 10, 7, 215)); c.text(80, 12.5, name, 13, CREAM + (255,), 'mm', 0.18)
        c.save(D, 'cap_name_' + l)
    for nm, col in (('n', None), ('t', TCOL), ('ct', CTCOL)):       # big capture ring (standing at a flag): 10 steps clockwise from the top
        for k in range(11):
            if nm == 'n' and k: break
            if nm != 'n' and k == 0: continue
            r = Art(84, 84)
            r.circ(42, 42, 40, fill=(8, 10, 7, 120))
            r.arc(42, 42, 38, 0, 360, (0, 0, 0, 190), 9)
            for t in range(10): r.arc(42, 42, 38, t * 36 - 0.6, t * 36 + 0.6, KEY + (120,), 9)
            if col:
                g = Art(84, 84); g.arc(42, 42, 37.5, 0, k * 36, col + (255,), 7); g.glow(2.0, 0.8); r.paste(g)
            r.save(D, 'ring_n' if nm == 'n' else 'ring_%s_%d' % (nm, k))
    c = Art(160, 24)
    c.rect(0, 0, 160, 24, 3, fill=RED + (240,)); c.text(80, 12.5, 'CONTESTED', 13, (24, 8, 6, 255), 'mm', 0.2)
    c.save(D, 'cap_contest')


def art_o2(D):
    """overhaul 2 pictures: the class popup plate and its line highlight, the missile seeker / lock marks and tone boxes, the aid pill"""
    a = plate(CLS_W, CLS_H, 44, None, GREEN, 232)
    a.line([(18, CLS_H - 38), (CLS_W - 18, CLS_H - 38)], KEY + (60,), 1)
    rows = Art(CLS_W, CLS_H)                                    # faint darker alternate rows so a 6-line list reads across 640 px
    for k in range(CLS_LINES):                                  # (on their own layer: a draw on the plate would replace its alpha)
        if k % 2 == 1: rows.rect(14, CLS_LY + k * CLS_DY - 1, CLS_W - 14, CLS_LY + k * CLS_DY + CLS_DY - 2, 2, fill=(0, 0, 0, 70))
    a.paste(rows)
    a.save(D, 'pl_cls')
    b = Art(CLS_W - 28, CLS_DY - 1)                             # the highlighted line ("> RIFLEMAN  3/99"): an amber band, brighter at the left
    im = np.zeros((int((CLS_DY - 1) * b.s), int((CLS_W - 28) * b.s), 4), np.float32); xx = np.linspace(0, 1, im.shape[1])[None, :]
    im[..., 0:3] = AMBER; im[..., 3] = np.clip(0.42 - xx * 0.34, 0, 1) * 255
    b.im = Image.fromarray(im.astype(np.uint8), 'RGBA'); b.d = ImageDraw.Draw(b.im)
    b.rect(0, 0, 4, CLS_DY - 1, fill=AMBER + (255,))
    b.save(D, 'cls_hl')
    # ---------------- missile cue: seeker (amber dashed diamond, the seeker hunting) / lock (red box + diamond, solid) / off-screen arrow
    dark = (16, 14, 10, 220); c = SB / 2; LK = (255, 70, 52)
    p = Art(SB, SB)
    for w, cc in ((5.0, dark), (2.2, AMBER + (255,))):
        pts = [(c, c - 30), (c + 30, c), (c, c + 30), (c - 30, c)]
        for i in range(4):                                        # dashed: each side in two dashes
            a0, a1 = pts[i], pts[(i + 1) % 4]
            for t0, t1 in ((0.08, 0.40), (0.60, 0.92)):
                p.line([(a0[0] + (a1[0] - a0[0]) * t0, a0[1] + (a1[1] - a0[1]) * t0), (a0[0] + (a1[0] - a0[0]) * t1, a0[1] + (a1[1] - a0[1]) * t1)], cc, w)
        p.circ(c, c, 3.0, fill=cc)
    p.glow(1.4, 0.5, AMBER); p.save(D, 'pip_msl_seek')
    p = Art(SB, SB)
    for w, cc in ((5.4, dark), (2.6, LK + (255,))):
        p.rect(c - 34, c - 34, c + 34, c + 34, outline=cc, width=w)
        p.poly([(c, c - 16), (c + 16, c), (c, c + 16), (c - 16, c)], outline=cc, width=w)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): p.line([(c + dx * 34, c + dy * 34), (c + dx * 44, c + dy * 44)], cc, w)
    p.glow(1.8, 0.8, LK); p.save(D, 'pip_msl_lock')
    p = Art(SB, SB)
    for w, cc in ((5.0, dark), (2.6, LK + (255,))):
        p.line([(c - 10, c - 20), (c + 14, c), (c - 10, c + 20)], cc, w); p.line([(c - 20, c - 20), (c + 4, c), (c - 20, c + 20)], cc, w)
    p.save(D, 'pip_edge_msl')
    for nm, col, fill in (('seek', AMBER, (12, 10, 6, 200)), ('lock', LK, (120, 18, 10, 225))):
        t = Art(MSL_W, MSL_H)
        t.rect(0, 0, MSL_W, MSL_H, 4, fill=fill, outline=col + (255,), width=1.6)
        for x in (10, MSL_W - 10): t.poly([(x, MSL_H / 2 - 5), (x + 5, MSL_H / 2), (x, MSL_H / 2 + 5), (x - 5, MSL_H / 2)], fill=col + (255,))
        t.glow(2.0, 0.6, col); t.save(D, 'msl_' + nm)
    # (overhaul 4: the aid pill and its pictures are gone)


def emblem(team, size=96):
    """side emblems: PAVN = the NLF's red-over-blue field with the gold star; US = a white star on a navy roundel with bars;
    neutral = a brass compass star (round / phase calls)"""
    a = Art(size, size); c = size / 2.0; R = size * 0.44
    if team == 't':
        a.circ(c, c, R + 2, fill=(10, 12, 8, 240))
        top = Art(size, size); top.circ(c, c, R, fill=(186, 36, 30, 255))
        bot = Art(size, size); bot.circ(c, c, R, fill=(30, 78, 160, 255))
        m = Art(size, size); m.rect(0, c, size, size, fill=(255, 255, 255, 255))
        bot.im.putalpha(ImageChops.multiply(bot.im.getchannel('A'), m.im.getchannel('A'))); a.paste(top); a.paste(bot)
        a.poly(star_pts(c, c + 1, R * 0.62, R * 0.25), fill=(250, 214, 64, 255))
        a.circ(c, c, R, outline=TCOL + (255,), width=2.4)
    elif team == 'ct':
        a.circ(c, c, R + 2, fill=(10, 12, 8, 240))
        a.circ(c, c, R, fill=(26, 40, 86, 255), outline=CTCOL + (255,), width=2.4)
        a.poly(star_pts(c, c + 1, R * 0.7, R * 0.28), fill=(246, 246, 240, 255))
        a.rect(c - R * 0.98, c - 3.5, c - R * 0.68, c + 3.5, fill=(246, 246, 240, 255)); a.rect(c + R * 0.68, c - 3.5, c + R * 0.98, c + 3.5, fill=(246, 246, 240, 255))
        a.rect(c - R * 0.98, c - 1.2, c - R * 0.68, c + 1.2, fill=(190, 40, 34, 255)); a.rect(c + R * 0.68, c - 1.2, c + R * 0.98, c + 1.2, fill=(190, 40, 34, 255))
    else:
        a.circ(c, c, R + 2, fill=(10, 12, 8, 230))
        a.circ(c, c, R, outline=AMBER + (255,), width=2.2)
        a.poly(star_pts(c, c, R * 0.8, R * 0.18, 4), fill=AMBER + (255,))
        a.poly(star_pts(c, c, R * 0.5, R * 0.14, 4, 45), fill=CREAM + (230,))
    a.glow(2.0, 0.5)
    return a


def art_overhaul(D):
    """overhaul 1 pictures: announcement, help popup, win screen, the shared sights, the pilot's helmet-sight symbology"""
    # ---------------- announcement: a wide dark band, a tone overlay (good / bad / neutral / warn) and the side emblem or flag letter
    a = Art(ANN_W, ANN_H)
    im = np.zeros((int(ANN_H * a.s), int(ANN_W * a.s), 4), np.float32); xx = np.linspace(-1, 1, im.shape[1])[None, :]
    im[..., 0:3] = (8, 10, 7); im[..., 3] = np.clip(1.3 - xx ** 2 * 1.3, 0, 1) * 205
    a.im = Image.fromarray(im.astype(np.uint8), 'RGBA'); a.d = ImageDraw.Draw(a.im)
    a.save(D, 'pl_ann')
    for nm, col in (('good', FEED_GOOD), ('bad', FEED_BAD), ('neutral', AMBER), ('warn', RED)):
        t = Art(ANN_W, ANN_H)
        for y in (5, ANN_H - 5):
            t.line([(70, y), (ANN_W - 70, y)], col + (240,), 2.0)
            for x in (70, ANN_W - 70): t.poly([(x, y - 5), (x + 6, y), (x, y + 5), (x - 6, y)], fill=col + (255,))
        if nm == 'warn':
            for x0 in (26, ANN_W - 58):
                for i in range(4): t.poly([(x0 + i * 9, 18), (x0 + i * 9 + 5, 18), (x0 + i * 9 - 3, ANN_H - 18), (x0 + i * 9 - 8, ANN_H - 18)], fill=col + (150,))
        t.glow(3.0, 0.7, col)
        t.save(D, 'an_' + nm)
    for tm in ('t', 'ct', 'n'):
        emblem(tm).save(D, 'em_' + tm)
        col = TCOL if tm == 't' else CTCOL if tm == 'ct' else AMBER
        for l, _ in FLAGS:
            b = Art(96, 96)
            b.circ(48, 48, 44, fill=(8, 10, 7, 240)); b.circ(48, 48, 40, fill=lerp3(col, (0, 0, 0), 0.6) + (255,), outline=col + (255,), width=4)
            b.text(48, 50, l.upper(), 50, CREAM + (255,), 'mm', shadow=True); b.glow(2.0, 0.5)
            b.save(D, 'an_l_%s_%s' % (tm, l))
    # ---------------- help popup: compact card, green header
    a = plate(HELP_W, HELP_H, 40, None, GREEN, 228)
    a.circ(HELP_W - 26, 20, 10, outline=GREEN + (255,), width=1.6); a.text(HELP_W - 26, 21, '?', 14, GREEN + (255,), 'mm')
    a.line([(18, HELP_H - 34), (HELP_W - 18, HELP_H - 34)], KEY + (60,), 1)
    a.save(D, 'pl_help')
    # ---------------- win screen
    a = plate(END_W, END_H, 0, None, KEY, 236)
    a.rect(0, 0, END_W, 118, 5, fill=(6, 8, 5, 200))
    a.line([(18, 186), (END_W - 18, 186)], KEY + (80,), 1)
    a.text(40, 204, 'TOP SOLDIERS', 11, GREY + (255,), 'lm', 0.24)
    a.text(530, 204, 'KILLS', 10, GREY + (255,), 'mm', 0.2); a.text(630, 204, 'CAPS', 10, GREY + (255,), 'mm', 0.2)
    rows = Art(END_W, END_H)                                    # (o2: on their own layer; drawn on the plate they punched lighter holes)
    for k in range(5):
        y = 218 + k * 34
        if k % 2 == 0: rows.rect(24, y, END_W - 24, y + 32, 2, fill=(0, 0, 0, 70))
    a.paste(rows)
    a.line([(18, END_H - 40), (END_W - 18, END_H - 40)], KEY + (60,), 1)
    for x0, tm in ((24, 't'), (END_W - 24 - 300, 'ct')):
        col = TCOL if tm == 't' else CTCOL
        a.rect(x0, 126, x0 + 300, 178, 3, fill=(0, 0, 0, 90), outline=col + (110,), width=0.8)
        put(a, emblem(tm, 44), x0 + 4, 130)
        a.text(x0 + 56, 140, 'PAVN' if tm == 't' else 'US', 11, col + (255,), 'lm', 0.22)
        a.text(x0 + 140, 140, 'TICKETS', 8.5, GREY + (230,), 'mm', 0.22, 'Regular'); a.text(x0 + 236, 140, 'FLAGS', 8.5, GREY + (230,), 'mm', 0.22, 'Regular')
    a.save(D, 'pl_end')
    for nm, col in (('t', TCOL), ('ct', CTCOL), ('n', GREY)):
        b = Art(END_W, 118)
        im = np.zeros((int(118 * b.s), int(END_W * b.s), 4), np.float32); xx = np.linspace(-1, 1, im.shape[1])[None, :]
        im[..., 0:3] = lerp3(col, (0, 0, 0), 0.35); im[..., 3] = np.clip(1.0 - np.abs(xx) ** 1.6, 0, 1) * 120
        b.im = Image.fromarray(im.astype(np.uint8), 'RGBA'); b.d = ImageDraw.Draw(b.im)
        b.line([(30, 112), (END_W - 30, 112)], col + (255,), 2.2); b.glow(2.0, 0.6, col)
        if nm != 'n': put(b, emblem(nm, 84), 20, 17); put(b, emblem(nm, 84), END_W - 104, 17)
        b.save(D, 'end_band_' + nm)
    # ---------------- shared sights: centre crosshair (show / hot / limit), pips, off-screen arrows
    dark = (16, 14, 10, 220)

    def cross(col, gap=7, arm=16, ring=0, brackets=None):
        x = Art(72, 72); c = 36
        for w, cc in ((4.2, dark), (1.8, col + (255,))):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                x.line([(c + dx * gap, c + dy * gap), (c + dx * (gap + arm), c + dy * (gap + arm))], cc, w)
            if ring: x.circ(c, c, ring, outline=cc, width=w)
        x.circ(c, c, 2.4, fill=dark); x.circ(c, c, 1.3, fill=col + (255,))
        if brackets:
            for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                br = [(c + sx * 31, c + sy * 20), (c + sx * 31, c + sy * 31), (c + sx * 20, c + sy * 31)]
                x.line(br, dark, 4.4); x.line(br, brackets + (255,), 2.2)
        return x
    cross(CREAM).save(D, 'xh_show')
    h_ = cross((255, 120, 60), ring=13); h_.glow(1.6, 0.8, (255, 90, 40)); h_.save(D, 'xh_hot')
    cross(CREAM, brackets=RED).save(D, 'xh_limit')
    p = Art(SB, SB); c = SB / 2                               # gun pip: ring and bead with four ticks
    for w, cc in ((5.0, dark), (2.2, CREAM + (255,))):
        p.circ(c, c, 22, outline=cc, width=w)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): p.line([(c + dx * 22, c + dy * 22), (c + dx * 31, c + dy * 31)], cc, w)
    p.circ(c, c, 3.6, fill=dark); p.circ(c, c, 2.2, fill=(240, 80, 50, 255))
    p.save(D, 'pip_gun')
    p = Art(SB, SB)                                           # rocket pip: an amber diamond with a centre cross
    for w, cc in ((5.0, dark), (2.2, AMBER + (255,))):
        p.poly([(c, c - 20), (c + 20, c), (c, c + 20), (c - 20, c)], outline=cc, width=w)
        p.line([(c - 8, c), (c + 8, c)], cc, w); p.line([(c, c - 8), (c, c + 8)], cc, w)
    p.glow(1.4, 0.5, AMBER); p.save(D, 'pip_rkt')
    p = Art(SB, SB)                                           # flight path marker: circle, wings, tail
    p.circ(c, c, 8, outline=HUDG + (255,), width=2.2)
    p.line([(c - 8, c), (c - 24, c)], HUDG + (255,), 2.2); p.line([(c + 8, c), (c + 24, c)], HUDG + (255,), 2.2); p.line([(c, c - 8), (c, c - 17)], HUDG + (255,), 2.2)
    halo(p, 1.6, 150); p.glow(1.4, 0.5, HUDG); p.save(D, 'pip_fpm')
    p = Art(SB, SB)                                           # boresight: the waterline "W"
    p.line([(c - 26, c), (c - 12, c), (c - 6, c + 8), (c, c), (c + 6, c + 8), (c + 12, c), (c + 26, c)], HUDG + (255,), 2.2)
    halo(p, 1.6, 150); p.glow(1.4, 0.5, HUDG); p.save(D, 'pip_bore')
    for nm, col in (('edge', CREAM), ('edge_rkt', AMBER)):    # off-screen arrow, pointing right (turned in 45 degree steps by the css)
        p = Art(SB, SB)
        for w, cc in ((5.0, dark), (2.4, col + (255,))): p.line([(c - 8, c - 18), (c + 14, c), (c - 8, c + 18)], cc, w)
        p.save(D, 'pip_' + nm)
    # ---------------- pilot helmet sight (green phosphor, dark halo, no picture of a cockpit)
    LW, LH = 520, 920; cx, cy = LW / 2.0, LH / 2.0
    L = Art(LW, LH)
    L.line([(14, cy), (cx - 64, cy)], HUDG + (255,), 2.4); L.line([(cx + 64, cy), (LW - 14, cy)], HUDG + (255,), 2.4)
    for deg in range(-35, 36, 5):
        if deg == 0: continue
        y = cy - deg * HMD_PPD
        if y < 6 or y > LH - 6: continue
        w0, w1 = 46, 126
        tick = 10 if deg > 0 else -10                         # end ticks point at the horizon
        for sx in (-1, 1):
            if deg > 0: L.line([(cx + sx * w0, y), (cx + sx * w1, y)], HUDG + (255,), 2.0)
            else:
                for k in range(3):
                    a0 = w0 + k * 28; L.line([(cx + sx * a0, y), (cx + sx * (a0 + 18), y)], HUDG + (255,), 2.0)
            L.line([(cx + sx * w0, y), (cx + sx * w0, y + tick)], HUDG + (255,), 2.0)
            if deg % 10 == 0: L.text(cx + sx * (w1 + 22), y + 0.5, str(abs(deg)), 13, HUDG + (255,), 'mm')
    halo(L, 1.8, 140); L.glow(1.2, 0.45, HUDG); L.save(D, 'hm_ladder')
    # bank scale (fixed) and its pointer (turned by the bank about the screen centre): ticks at 0, 10, 20, 30, 45, 60 each way
    BR = HMD_BANK_R; bw_, bh_ = 2 * BR + 60, 150; bcx, bcy = bw_ / 2.0, BR + 30.0
    b = Art(bw_, bh_)
    for a_ in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60):
        r0 = BR; r1 = r0 - (16 if a_ % 30 == 0 or abs(a_) == 45 else 9)      # ticks inward: the arc's top stays under the warning lamps
        sa, ca = math.sin(math.radians(a_)), math.cos(math.radians(a_))
        b.line([(bcx + r0 * sa, bcy - r0 * ca), (bcx + r1 * sa, bcy - r1 * ca)], HUDG + (255,), 2.2 if a_ % 30 == 0 else 1.6)
    b.arc(bcx, bcy, BR, -60, 60, HUDG + (200,), 1.4)
    halo(b, 1.6, 130); b.glow(1.0, 0.4, HUDG); b.save(D, 'hm_bank')
    b = Art(2 * BR, 2 * BR); b.poly([(BR, 22.0), (BR - 8, 37.0), (BR + 8, 37.0)], fill=HUDG + (255,))
    halo(b, 1.4, 150); b.save(D, 'hm_bank_ptr')

    def box(w, h, cap, align='l'):
        b = Art(w, h + 16)
        b.text(4 if align == 'l' else w - 4, 7, cap, 10, HUDG + (255,), 'lm' if align == 'l' else 'rm', 0.2)
        b.rect(1, 16, w - 1, h + 15, 3, outline=HUDG + (255,), width=1.8)
        halo(b, 1.6, 120); b.glow(1.0, 0.4, HUDG); return b
    box(120, 50, 'IAS  KM/H').save(D, 'hm_box_ias')
    box(120, 50, 'RALT  M', 'r').save(D, 'hm_box_alt')
    v = Art(36, 240)                                          # VSI scale: +-10 m/s, 11 px per step of 1 m/s
    v.line([(10, 10), (10, 230)], HUDG + (255,), 1.8)
    for k in range(-10, 11):
        y = 120 - k * 11; v.line([(10, y), (10 + (12 if k % 5 == 0 else 6), y)], HUDG + (255,), 1.8 if k % 5 == 0 else 1.2)
    v.text(30, 12, '+', 11, HUDG + (255,), 'mm'); v.text(30, 228, '-', 13, HUDG + (255,), 'mm')
    halo(v, 1.6, 120); v.glow(1.0, 0.4, HUDG); v.save(D, 'hm_vsi')
    v = Art(36, 16); v.poly([(2, 8), (14, 1), (34, 1), (34, 15), (14, 15)], fill=HUDG + (255,)); halo(v, 1.4, 140); v.save(D, 'hm_vsi_ptr')
    # engine gauges: TQ (0-130 %, red over 100), NR (0-115 %, green band 95-105, red under 90 / over 110), collective (0-100 %)
    GW, GH, BY, BHt = 190, 180, 22, 130
    g = Art(GW, GH)
    g.text(GW / 2, 8, 'ENGINE / ROTOR', 9, HUDG + (230,), 'mm', 0.2)
    for i, (cap, top) in enumerate((('TQ', 1.30), ('NR', 1.15), ('COL', 1.00))):
        x = 24 + i * 60
        g.rect(x - 2, BY - 2, x + 20, BY + BHt + 2, 2, outline=HUDG + (200,), width=1.2)
        g.text(x + 9, BY + BHt + 14, cap, 11, HUDG + (255,), 'mm', 0.16)
        yv = lambda f: BY + BHt - BHt * f / top
        for f in [q / 10.0 for q in range(0, int(top * 10) + 1)]:
            g.line([(x - 8, yv(f)), (x - 3, yv(f))], HUDG + (200,), 1.0 if (round(f * 10) % 5) else 1.6)
        if cap == 'TQ': g.line([(x - 10, yv(1.0)), (x + 24, yv(1.0))], RED + (255,), 2.0)
        if cap == 'NR':
            g.rect(x + 22, yv(1.05), x + 26, yv(0.95), fill=HUDG + (255,))
            g.line([(x - 10, yv(0.9)), (x + 24, yv(0.9))], RED + (255,), 1.6); g.line([(x - 10, yv(1.1)), (x + 24, yv(1.1))], RED + (255,), 1.6)
    halo(g, 1.6, 130); g.glow(1.0, 0.35, HUDG); g.save(D, 'hm_gauges')
    for nm, top, red in (('tq', 1.30, 1.0), ('nr', 1.15, 9), ('col', 1.0, 9)):
        f = Art(18, BHt)
        n = 26
        for i in range(n):
            frac = (i + 1) / float(n) * top; y1 = BHt - i * BHt / float(n); y0 = y1 - BHt / float(n) + 1.2
            col = RED if frac > red + 1e-6 else HUDG
            f.rect(0, y0, 18, y1, fill=col + (235,))
        frames_v(D, f, nm, 20)
    s = Art(170, 30)                                          # slip indicator: a tube with two lubber lines
    s.rect(2, 4, 168, 26, 11, outline=HUDG + (220,), width=1.6)
    s.line([(85 - 14, 1), (85 - 14, 29)], HUDG + (255,), 1.8); s.line([(85 + 14, 1), (85 + 14, 29)], HUDG + (255,), 1.8)
    halo(s, 1.6, 130); s.save(D, 'hm_slip')
    s = Art(22, 22); s.circ(11, 11, 9, fill=HUDG + (255,), outline=(10, 30, 14, 255), width=1.4); halo(s, 1.2, 150); s.save(D, 'hm_ball')
    for nm, txt, on in (('hm_hold_off', '[R] HOVER HOLD', False), ('hm_hold_on', '[R] HOVER HOLD', True),
                        ('hm_v_cockpit', '[F] VIEW  COCKPIT', True), ('hm_v_chase', '[F] VIEW  CHASE', True)):
        l = Art(150, 30)
        if on and nm.startswith('hm_hold'):
            l.rect(1, 1, 149, 29, 3, fill=HUDG + (235,)); l.text(75, 15.5, txt, 12, (8, 30, 12, 255), 'mm', 0.08)
        else:
            l.rect(1, 1, 149, 29, 3, outline=HUDG + ((255,) if on else (110,)), width=1.4)
            l.text(75, 15.5, txt, 12, HUDG + ((255,) if on else (120,)), 'mm', 0.08)
            halo(l, 1.4, 120)
        l.save(D, nm)
    l = Art(154, 30)
    l.rect(0, 0, 154, 30, 3, fill=(226, 52, 36, 245)); l.rect(1, 1, 153, 11, 3, fill=(255, 126, 100, 255)); l.glow(2.2, 0.8, RED)
    l.save(D, 'hm_warn')
    h_ = Art(580, 28)      # (overhaul 4 integration: 80 px wider for the weapon line 'RKT 4   GUN 400   MSL 4' / 'BRG 16 ...')
    h_.text(8, 14.5, 'AIRFRAME', 11, HUDG + (255,), 'lm', 0.2)
    h_.rect(92, 4, 320, 24, 2, outline=HUDG + (200,), width=1.2)
    halo(h_, 1.6, 140); h_.save(D, 'hm_hpframe')


def dial_face(kind):
    a = Art(G, G)
    c = G / 2.0; R = G * 0.445
    n = int(G * a.s)
    yy, xx = np.mgrid[0:n, 0:n] / float(n)
    r = np.hypot(xx - 0.5, yy - 0.5) * 2
    lum = np.clip(1.0 - 0.75 * np.hypot(xx - 0.36, yy - 0.30), 0.2, 1.0)      # deep green-black glass, lighter upper left
    rgb = np.stack([10 + 12 * lum, 17 + 26 * lum, 13 + 17 * lum], -1) + noise_img(n, n, 5, 0.5, 5.0)[..., None]
    al = np.clip((0.985 - r) * n / 3.0, 0, 1) * 255
    a.im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al]).astype(np.uint8), 'RGBA'); a.d = ImageDraw.Draw(a.im)
    m = Art(G, G)                                           # the phosphor markings (they get the glow)
    pt = lambda ang, rad: (c + rad * math.sin(math.radians(ang)), c - rad * math.cos(math.radians(ang)))

    def tick(ang, l, w, col=PHOS): m.line([pt(ang, R - l), pt(ang, R)], col + (255,), w)

    def num(ang, s_, rad=R - 21, size=13, col=PHOS): m.text(*pt(ang, rad), s_, size, col + (255,), 'mm')
    unit = None
    if kind == 'asi':                                       # 0..100 km/h over 300 degrees clockwise from the top
        m.arc(c, c, R - 1.5, 0, 240, GREEN + (150,), 2.2); m.arc(c, c, R - 1.5, 240, 270, AMBER + (255,), 2.6); m.arc(c, c, R - 1.5, 270, 300, RED + (255,), 2.6)
        for v in range(0, 101, 5): tick(v * 3.0, 11 if v % 10 == 0 else 6, 1.8 if v % 10 == 0 else 1.0)
        for v in range(0, 101, 20): num(v * 3.0, str(v))
        m.text(c, c + 19, 'AIRSPEED', 7.5, PHOS + (210,), 'mm', 0.16); unit = 'KM/H'
    elif kind == 'alt':                                     # one turn = 100 m
        for v in range(0, 100, 2): tick(v * 3.6, 11 if v % 10 == 0 else 5, 1.8 if v % 10 == 0 else 1.0)
        for v in range(10): num(v * 36.0, str(v), size=14)
        m.text(c, c + 19, 'RADAR ALT', 7.5, PHOS + (210,), 'mm', 0.16); unit = 'x 10 M'
    else:                                                   # zero at 9 o'clock, +-10 m/s = +-135 degrees
        for v in range(-10, 11): tick(270 + v * 13.5, 11 if v % 5 == 0 else 6, 1.8 if v % 5 == 0 else 1.0)
        for v, s_ in ((0, '0'), (5, '5'), (-5, '5'), (10, '10'), (-10, '10')): num(270 + v * 13.5, s_)
        m.arc(c, c, R - 1.5, 135, 202.5, RED + (230,), 2.6)                       # sinking faster than 5 m/s
        m.text(c - 4, c - 27, 'UP', 8, PHOS + (230,), 'mm', 0.1); m.text(c - 4, c + 28, 'DN', 8, PHOS + (230,), 'mm', 0.1)
        m.text(c + 30, c - 6, 'VERT', 7.5, PHOS + (210,), 'mm', 0.16); m.text(c + 30, c + 5, 'M / S', 7, PHOS + (180,), 'mm', 0.1, 'Regular')
    if unit:                                                # the digital window under the hub
        m.rect(c - 25, c - 35, c + 25, c - 14, 2, fill=(2, 5, 3, 255), outline=PHOS + (150,), width=0.8)
        m.text(c, c + 29, unit, 6.5, PHOS + (190,), 'mm', 0.16, 'Regular')
    m.glow(1.6, 0.55, PHOS)
    a.paste(m)
    return a


def bezel(ai=False):
    """the ring round a gauge: black anodised metal with a worn lip, four screws, inner shadow and the glass glint"""
    a = Art(G, G); n = int(G * a.s)
    yy, xx = np.mgrid[0:n, 0:n] / float(n)
    dx, dy = xx - 0.5, yy - 0.5
    r = np.hypot(dx, dy) * 2; ang = np.arctan2(dy, dx)
    inner = 0.84 if ai else 0.915
    lum = 0.5 + 0.5 * np.cos(ang + 2.4)                     # lit from the upper left
    ring = np.clip((r - inner) * n / 4.0, 0, 1) * np.clip((1.0 - r) * n / 3.0, 0, 1)
    prof = np.clip((r - inner) / (1 - inner), 0, 1)
    shade = 24 + 64 * lum * np.sin(prof * np.pi) ** 0.7
    rgb = np.stack([shade * 0.95, shade, shade * 0.86], -1) + noise_img(n, n, 8, 0.7, 7.0)[..., None]
    lip = np.clip(1 - np.abs(r - inner) * n / 5.0, 0, 1)
    rgb = rgb + lip[..., None] * (lum[..., None] * 100 - 30)
    inside = r < inner
    sh = np.clip((r - (inner - 0.18)) / 0.18, 0, 1) ** 2 * 150            # shadow the bezel throws on the glass
    gl = np.clip(1 - np.hypot(xx - 0.34, yy - 0.27) / 0.24, 0, 1) ** 2 * 40 + \
        np.clip(1 - np.abs(r - (inner - 0.07)) / 0.03, 0, 1) * np.clip(np.cos(ang - 0.9), 0, 1) ** 3 * 30
    lit = gl > 1
    rgb_in = np.where(lit[..., None], np.array([200.0, 240.0, 210.0]), 0.0)
    al_in = np.where(lit, gl, sh)
    out_rgb = np.where(inside[..., None], rgb_in, rgb); out_a = np.where(inside, al_in, ring * 255)
    a.im = Image.fromarray(np.dstack([np.clip(out_rgb, 0, 255), np.clip(out_a, 0, 255)]).astype(np.uint8), 'RGBA'); a.d = ImageDraw.Draw(a.im)
    c = G / 2.0
    if not ai:
        for q in (45, 135, 225, 315):
            x, y = c + math.cos(math.radians(q)) * G * 0.478, c + math.sin(math.radians(q)) * G * 0.478
            a.circ(x, y, 2.6, fill=(60, 64, 52, 255), outline=(8, 9, 7, 255), width=0.6); a.line([(x - 1.8, y - 0.9), (x + 1.8, y + 0.9)], (10, 11, 9, 255), 0.7)
    else:
        R = G * 0.5 * inner
        pt = lambda an, rad: (c + rad * math.sin(math.radians(an)), c - rad * math.cos(math.radians(an)))
        for an in (-60, -45, -30, -20, -10, 10, 20, 30, 45, 60):
            a.line([pt(an, R + 1.5), pt(an, R + (9 if an % 30 == 0 else 6))], CREAM + (255,), 1.6 if an % 30 == 0 else 1.0)
        a.poly([pt(0, R + 1.5), pt(-4.5, R + 10), pt(4.5, R + 10)], fill=CREAM + (255,))
        sh_ = Art(G, G); o = Art(G, G)                       # the fixed aircraft symbol
        for sx in (-1, 1):
            sh_.line([(c + sx * 40, c + 1.5), (c + sx * 14, c + 1.5), (c + sx * 8, c + 8.5)], (0, 0, 0, 170), 3.8)
            o.line([(c + sx * 40, c), (c + sx * 14, c), (c + sx * 8, c + 7)], AMBER + (255,), 3)
        o.circ(c, c, 2.6, fill=AMBER + (255,))
        a.paste(sh_); a.paste(o)
    return a


def needle(left=False):
    a = Art(G, G); c = G / 2.0
    sh = Art(G, G); sh.poly([(c + 1.5, c - G * 0.40 + 2), (c + 4.3, c + 2), (c + 1.5, c + G * 0.10 + 2), (c - 1.3, c + 2)], fill=(0, 0, 0, 150))
    sh.im = sh.im.filter(ImageFilter.GaussianBlur(1.2 * sh.s)); a.paste(sh)
    a.poly([(c, c - G * 0.40), (c + 2.6, c - 6), (c + 2.6, c + G * 0.10), (c - 2.6, c + G * 0.10), (c - 2.6, c - 6)], fill=(238, 240, 230, 255))
    a.poly([(c, c - G * 0.40), (c + 2.0, c - G * 0.27), (c - 2.0, c - G * 0.27)], fill=AMBER + (255,))
    a.rect(c - 2.6, c + G * 0.05, c + 2.6, c + G * 0.10, fill=(30, 32, 28, 255))
    a.circ(c, c, 7, fill=(22, 24, 20, 255), outline=(90, 94, 80, 255), width=1); a.circ(c - 1.5, c - 1.5, 2, fill=(120, 124, 108, 255))
    if left: a.im = a.im.rotate(90, resample=Image.BICUBIC); a.d = ImageDraw.Draw(a.im)      # the VSI's zero is at 9 o'clock
    return a


AI_R = G * 0.5 * 0.84 + 1.5                                 # radius of the horizon disc (just under the bezel's lip)


def ai_disc(shift):
    """the horizon ball as seen through the window, horizon `shift` px below the centre (positive = nose up): a round picture,
    transparent outside the disc, so the roll rotation never shows a corner. One picture per pitch step (ai_0..ai_20)."""
    a = Art(G, G, k=3); n = int(G * a.s); c = G / 2.0; s = a.s
    yy, xx = np.mgrid[0:n, 0:n] / float(s)
    dy = yy - (c + shift)                                   # px below the horizon line
    t_sky = np.clip(-dy / 70.0, 0, 1); t_gnd = np.clip(dy / 70.0, 0, 1)
    sky = np.array([88, 150, 168]) * (1 - t_sky[..., None]) + np.array([30, 74, 98]) * t_sky[..., None]       # paler at the horizon
    gnd = np.array([122, 88, 50]) * (1 - t_gnd[..., None]) + np.array([62, 44, 26]) * t_gnd[..., None]
    rgb = np.where((dy < 0)[..., None], sky, gnd)
    rr = np.hypot(xx - c, yy - c)
    al = np.clip((AI_R - rr) * s / 1.5, 0, 1) * 255
    a.im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al]).astype(np.uint8), 'RGBA'); a.d = ImageDraw.Draw(a.im)
    m = Art(G, G, k=3); W_ = (248, 246, 232, 255)
    m.line([(0, c + shift), (G, c + shift)], W_, 1.6)
    for deg in range(-40, 41, 5):
        if deg == 0: continue
        y = c + shift - deg * AI_PPD
        if y < 4 or y > G - 4: continue
        w = 20 if deg % 10 == 0 else 9
        m.line([(c - w, y), (c + w, y)], W_, 1.3 if deg % 10 == 0 else 1.0)
        if deg % 10 == 0:
            for sx in (-1, 1): m.text(c + sx * (w + 8), y + 0.4, str(abs(deg)), 8, W_, 'mm')
    sh =Art(G, G, k=3); sh.im = m.im.filter(ImageFilter.GaussianBlur(0.8 * m.s)); sh.im.putalpha(sh.im.getchannel('A').point(lambda v: int(v * 0.6)))
    sh.im = Image.merge('RGBA', [Image.new('L', sh.im.size, 0)] * 3 + [sh.im.getchannel('A')])
    a.paste(sh); a.paste(m)
    a.im.putalpha(ImageChops.multiply(a.im.getchannel('A'), Image.fromarray(al.astype(np.uint8))))
    return a


def gauge_blank():
    """the cover plate in a gauge well for seats that do not get that instrument (gunner, rider)"""
    a = Art(G, G); c = G / 2.0
    a.circ(c, c, G * 0.47, fill=(46, 51, 36, 255), outline=(16, 18, 13, 255), width=2.2)
    a.circ(c, c, G * 0.47 - 3, outline=(96, 102, 76, 160), width=0.8)
    for q in (45, 135, 225, 315):
        x, y = c + math.cos(math.radians(q)) * G * 0.36, c + math.sin(math.radians(q)) * G * 0.36
        a.circ(x, y, 3.2, fill=(66, 70, 54, 255), outline=(12, 13, 10, 255), width=0.7); a.line([(x - 2.2, y - 1), (x + 2.2, y + 1)], (14, 15, 11, 255), 0.8)
    a.text(c, c + 1, 'NOT FITTED', 9, (150, 152, 120, 190), 'mm', 0.2)
    return a


def ai_pointer():
    a = Art(G, G); c = G / 2.0; R = G * 0.5 * 0.84
    a.poly([(c, c - R + 1), (c - 4.5, c - R + 11), (c + 4.5, c - R + 11)], fill=AMBER + (255,), outline=(20, 14, 6, 255), width=0.6)
    return a


def art_fly(D):
    for k in ('asi', 'alt', 'vsi'): dial_face(k).save(D, 'g_' + k)
    bezel().save(D, 'g_bezel')
    needle().save(D, 'g_needle'); needle(True).save(D, 'g_needle_vsi')
    for k in range(21): ai_disc((k - 10) * 2 * AI_PPD).save(D, 'ai_%d' % k)
    ai_pointer().save(D, 'ai_ptr'); gauge_blank().save(D, 'g_blank')
    for old in ('ai_card.png', 'tape.png', 'hp_fill.png', 'hold_fill.png', 'heat_fill.png', 'tk_t.png', 'tk_ct.png', 'flagcap_n.png', 'flagcap_t.png', 'flagcap_ct.png'):
        if os.path.exists(os.path.join(D, old)): os.remove(os.path.join(D, old))      # pass 1 pictures the frames replace
    W, H = 716, 200                                          # the dash: olive-drab panel, gauge wells, a top strip
    a = Art(W, H)
    a.poly([(18, 0), (W - 18, 0), (W, 22), (W, H), (0, H), (0, 22)], fill=(52, 58, 40, 246))
    im = np.asarray(a.im, np.float32).copy()
    n = noise_img(im.shape[1], im.shape[0], 21, 0.8, 16.0) + noise_img(im.shape[1], im.shape[0], 22, 6.0, 30.0)
    yy = np.linspace(0, 1, im.shape[0])[:, None]
    im[..., :3] = np.clip(im[..., :3] * (1.08 - 0.34 * yy[..., None]) + n[..., None], 0, 255)
    a.im = Image.fromarray(im.astype(np.uint8)); a.d = ImageDraw.Draw(a.im)
    a.line([(18, 1), (W - 18, 1)], (150, 156, 120, 200), 1.2); a.line([(18, 0), (0, 22)], (120, 126, 96, 200), 1.2); a.line([(W - 18, 0), (W, 22)], (20, 22, 16, 220), 1.2)
    for x in GX:
        a.circ(x + G / 2, GY + G / 2, G / 2 + 3, fill=(14, 16, 12, 255), outline=(96, 102, 78, 255), width=1)
    for x in (10, W - 10):
        for y in (34, 110, 188): a.circ(x, y, 2.6, fill=(34, 38, 28, 255), outline=(110, 116, 90, 255), width=0.6)
    a.text(HPX - 10, 23, 'AIRFRAME', 10, CREAM + (235,), 'rm', 0.16)
    a.rect(HPX - 4, 13, HPX + 220 + 2, 33, 2, fill=(8, 10, 7, 255), outline=(110, 116, 90, 255), width=0.8)
    seg_track(a, HPX, 16, 20, 11, 14, col=(22, 26, 18, 255), edge=(60, 66, 50, 255))
    a.rect(RTBX, 10, RTBX + 64, 36, 3, fill=(40, 10, 8, 255), outline=(110, 116, 90, 255), width=0.8); a.text(RTBX + 32, 23.5, 'RTB', 14, (110, 34, 26, 255), 'mm', 0.2)
    a.rect(RKX, 10, RKX + 140, 36, 3, fill=(4, 8, 5, 255), outline=(110, 116, 90, 255), width=0.8)
    a.save(D, 'dash')
    # the horizon's window is a square (Panorama clips to rectangles): the bezel picture carries the dash's own pixels
    # outside the ring, so the card's corners never show
    bz = bezel(True).out(); dz = a.out().crop((GX[1] * 2, GY * 2, (GX[1] + G) * 2, (GY + G) * 2))
    n_ = G * 2; yy_, xx_ = np.mgrid[0:n_, 0:n_]; rr_ = np.hypot(xx_ - n_ / 2 + 0.5, yy_ - n_ / 2 + 0.5) / (n_ / 2)
    dz.putalpha(Image.fromarray((np.clip((rr_ - 0.93) * 40, 0, 1) * 255).astype(np.uint8)))
    Image.alpha_composite(dz, bz).save(os.path.join(D, 'g_bezel_ai.png'), optimize=True)
    l = Art(64, 26)
    l.rect(0, 0, 64, 26, 3, fill=(236, 60, 40, 255)); l.rect(1, 1, 63, 10, 3, fill=(255, 130, 100, 255)); l.text(32, 13.5, 'RTB', 14, (40, 6, 4, 255), 'mm', 0.2)
    l.save(D, 'rtb_on')
    frames(D, seg_fill(20, 11, 14, lambda i: (226, 62, 44) if i < 7 else ((240, 190, 80) if i < 10 else (132, 214, 150))), 'hp', 20)
    TW = 72 * TAPE_STEP + TAPE_WIN                           # heading 0 sits at TAPE_WIN / 2 when the tape is not shifted
    t = Art(TW, TAPE_H)
    t.rect(0, 0, TW, TAPE_H, fill=(6, 12, 8, 235))
    names = {0: 'N', 90: 'E', 180: 'S', 270: 'W'}
    for deg in range(-90, 451, 5):
        x = TAPE_WIN / 2 + deg / 5.0 * TAPE_STEP
        if x < -10 or x > TW + 10: continue
        dd = deg % 360
        t.line([(x, TAPE_H - (11 if dd % 30 == 0 else (8 if dd % 10 == 0 else 5))), (x, TAPE_H)], PHOS + (255,), 1.6 if dd % 30 == 0 else 1.0)
        if dd % 30 == 0: t.text(x, 12.5, names.get(dd, '%02d' % (dd // 10)), 15 if dd in names else 13, (AMBER if dd in names else PHOS) + (255,), 'mm', 0.04)
    t.glow(1.4, 0.45, PHOS)
    full = t.out(); k_ = t.k                                 # one window-sized picture per heading step (tape_0..tape_71)
    for h_ in range(72):
        x0 = int(round(h_ * TAPE_STEP * k_))
        full.crop((x0, 0, x0 + TAPE_WIN * k_, TAPE_H * k_)).save(os.path.join(D, 'tape_%d.png' % h_), optimize=True)
    FW = TAPE_WIN + 24
    fr = Art(FW, 86); cx = FW / 2.0
    for i in range(34):                                      # glass fade at both ends of the window
        al = int(215 * (1 - i / 34.0) ** 1.5)
        fr.rect(12 + i, 12, 13 + i, TAPE_H + 12, fill=(6, 10, 7, al)); fr.rect(FW - 13 - i, 12, FW - 12 - i, TAPE_H + 12, fill=(6, 10, 7, al))
    fr.rect(6, 6, FW - 6, TAPE_H + 18, 4, outline=(14, 16, 12, 255), width=7); fr.rect(8, 8, FW - 8, TAPE_H + 16, 3, outline=(104, 110, 84, 255), width=2.2)
    fr.poly([(cx, 24), (cx - 7, 9), (cx + 7, 9)], fill=AMBER + (255,), outline=(20, 14, 6, 255), width=0.6)
    fr.line([(cx, 24), (cx, TAPE_H + 12)], AMBER + (210,), 1.2)
    fr.rect(cx - 36, TAPE_H + 22, cx + 36, 84, 3, fill=(4, 8, 5, 240), outline=AMBER + (220,), width=1.2)
    fr.save(D, 'tape_frame')
    plate(280, 196, 34, 'CREW', GREEN, 208).save(D, 'pl_crew')


def marker(kind, sel=False):
    a = Art(MK, MK); c = MK / 2.0
    pale = (246, 240, 214)
    if kind == 'ret':
        for w, cc in ((4.6, pale + (235,)), (2.0, (20, 22, 18, 255))):
            a.circ(c, c, 13, outline=cc, width=w)
            for q in range(4):
                dx, dy = math.cos(q * math.pi / 2), math.sin(q * math.pi / 2)
                a.line([(c + dx * 7, c + dy * 7), (c + dx * 29, c + dy * 29)], cc, w)
        a.circ(c, c, 1.6, fill=RED + (255,))
    elif kind == 'lock':
        for w, cc in ((5.0, pale + (230,)), (2.4, (196, 30, 22, 255))):
            a.poly([(c, c - 11), (c + 11, c), (c, c + 11), (c - 11, c)], outline=cc, width=w)
        a.line([(c - 4, c), (c + 4, c)], (196, 30, 22, 255), 1.6); a.line([(c, c - 4), (c, c + 4)], (196, 30, 22, 255), 1.6)
    elif kind == 'gpos':
        a.line([(c, c - 9), (c, c - 18)], (22, 60, 140, 255), 2.6)
        a.rect(c - 9, c - 9, c + 9, c + 9, 2, fill=pale + (240,), outline=(22, 60, 140, 255), width=2.4)
        a.circ(c, c, 3.4, fill=(22, 60, 140, 255))
    elif kind == 'imp':
        for w, cc in ((5.0, pale + (220,)), (2.6, (30, 26, 22, 255))):
            a.line([(c - 8, c - 8), (c + 8, c + 8)], cc, w); a.line([(c - 8, c + 8), (c + 8, c - 8)], cc, w)
    elif kind == 'msn':
        col = (236, 120, 20)
        if sel:
            for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                br = [(c + sx * 22, c + sy * 12), (c + sx * 22, c + sy * 22), (c + sx * 12, c + sy * 22)]
                a.line(br, (20, 18, 14, 255), 3.4); a.line(br, (255, 236, 150, 255), 1.6)
        a.circ(c, c, 12, fill=pale + (215,), outline=(20, 18, 14, 255), width=4.4); a.circ(c, c, 12, outline=col + (255,), width=2.6)
        a.poly([(c - 2, c + 1), (c - 2, c - 7), (c + 7, c - 3)], fill=col + (255,)); a.line([(c - 2, c - 7), (c - 2, c + 7)], (20, 18, 14, 255), 1.6)
    elif kind == 'fl':
        col = (214, 26, 20); pts = []
        for k in range(16):
            r = 15 if k % 2 == 0 else 7; q = k * math.pi / 8
            pts.append((c + r * math.sin(q), c - r * math.cos(q)))
        a.poly(pts, fill=(255, 226, 120, 240) if sel else pale + (225,), outline=col + (255,), width=2.2)
        a.circ(c, c, 3, fill=col + (255,))
        if sel: a.circ(c, c, 21, outline=(20, 18, 14, 255), width=3.0); a.circ(c, c, 21, outline=(255, 236, 150, 255), width=1.4)
    return a


def art_board(D):
    for k in ('ret', 'lock', 'gpos', 'imp', 'msn', 'fl'): marker(k).save(D, 'm_' + k)
    marker('msn', True).save(D, 'm_msn_sel'); marker('fl', True).save(D, 'm_fl_sel')
    for i in range(CEP_N):
        r = (i + 1) * CEP_STEP * BOARD_PX / (2.0 * BOARD_EXT)
        a = Art(MK, MK)
        a.circ(MK / 2, MK / 2, r, fill=(196, 30, 22, 36))
        for k in range(0, 360, 30): a.arc(MK / 2, MK / 2, r, k, k + 20, (196, 30, 22, 255), 1.5)
        a.save(D, 'cep%d' % i)
    W, H = BW, BH
    a = plate(W, H, 40, 'FIRE DIRECTION CENTER', AMBER, 246, sub='PLOTTING BOARD   1:25 000   GRID A-P / 1-16')
    a.rect(MX - 3, MY - 3, MX + BOARD_PX + 3, MY + BOARD_PX + 3, 0, fill=(6, 8, 5, 255), outline=(110, 116, 90, 255), width=1.2)
    for (nm, lab, col, lx, ly) in LAMPS:                     # state lamps, unlit
        a.rect(SX + lx, MY + ly, SX + lx + 108, MY + ly + 32, 3, fill=lerp3(col, (0, 0, 0), 0.86) + (255,), outline=(90, 96, 74, 255), width=0.8)
        a.text(SX + lx + 54, MY + ly + 16.5, lab, 12, lerp3(col, (0, 0, 0), 0.55) + (255,), 'mm', 0.16)
    for y in (84, 254, 484): a.line([(SX, MY + y), (SX + 224, MY + y)], KEY + (60,), 1)
    a.text(SX, MY + 272, 'LEGEND', 10, GREY + (255,), 'lm', 0.22)
    leg = [('ret', 'YOUR RETICLE'), ('lock', 'LOCKED TARGET, 50 % CIRCLE'), ('gpos', 'YOUR GUN'), ('imp', 'YOUR LAST IMPACTS'), ('msn', 'FIRE MISSION FROM THE FIELD'), ('fl', 'ENEMY GUN FLASH')]
    for i, (k, txt) in enumerate(leg):
        y = MY + 300 + i * 30
        a.rect(SX, y - 13, SX + 30, y + 13, 2, fill=(206, 198, 170, 255))
        mk_ = marker(k).im.resize((int(34 * a.s), int(34 * a.s)), Image.LANCZOS)
        a.im.alpha_composite(mk_, (int((SX - 2) * a.s), int((y - 17) * a.s))); a.d = ImageDraw.Draw(a.im)
        a.text(SX + 40, y + 0.5, txt, 10, CREAM + (235,), 'lm', 0.04, 'Regular')
    a.text(SX, MY + 502, 'CONTROLS', 10, GREY + (255,), 'lm', 0.22)
    keys = [('W A S D', 'move the reticle'), ('SHIFT', 'fine steps'), ('R', 'next mission / flash'), ('MOUSE 1', 'lock, then fire'), ('E', 'leave the board')]
    for i, (k, txt) in enumerate(keys):
        y = MY + 528 + i * 24
        a.rect(SX, y - 9, SX + 66, y + 9, 3, outline=CREAM + (220,), width=0.8); a.text(SX + 33, y + 0.5, k, 9.5, CREAM + (255,), 'mm', 0.08)
        a.text(SX + 76, y + 0.5, txt, 10.5, CREAM + (220,), 'lm', 0.04, 'Regular')
    a.rect(12, FY - 4, W - 12, H - 12, 3, fill=(0, 0, 0, 120), outline=KEY + (60,), width=0.8)
    a.save(D, 'pl_board')
    for (nm, lab, col, lx, ly) in LAMPS:
        l = Art(108, 32)
        l.rect(0, 0, 108, 32, 3, fill=tuple(col) + (255,)); l.rect(1, 1, 107, 12, 3, fill=lerp3(col, (255, 255, 255), 0.4) + (255,))
        l.text(54, 16.5, lab, 12, lerp3(col, (0, 0, 0), 0.85) + (255,), 'mm', 0.16)
        l.save(D, 'lamp_' + nm)
    n = BOARD_PX                                             # the glass over the map: edge shadow and a soft reflection
    yy, xx = np.mgrid[0:n, 0:n] / float(n)
    e = np.minimum(np.minimum(xx, 1 - xx), np.minimum(yy, 1 - yy))
    sh = np.clip(1 - e / 0.035, 0, 1) ** 2 * 150
    gl = np.clip(1 - np.abs((xx + yy) - 0.42) / 0.10, 0, 1) ** 2 * 18
    rgb = np.where(gl > sh, 255, 0)
    Image.fromarray(np.dstack([rgb, rgb, rgb, np.maximum(sh, gl)]).astype(np.uint8), 'RGBA').save(os.path.join(D, 'board_glass.png'), optimize=True)


# ================================================================ layout + css
# pictures earlier passes wrote that nothing names any more (the overhaul 1 objective strip replaced them)
RETIRED = re.compile(r'^(flag_(n|t|ct|warn|here)|flagcap_(t|ct)_\d+|flag_l_[a-e]|pl_req|req_ready|pl_aid|aid_(ready|wait))\.png$')   # (o4: req row, aid pill)
# the animation names (bare in animation-name, single-quoted in @keyframes: the form every HUD that loads clean in CS2 uses;
# pass 2 quoted animation-name, the most likely cause of the Panorama css error, docs/OVERHAUL_1_FINDINGS.json hud-panorama)
KEYFRAMES = {
    'mvblink': '0% { opacity: 1.0; } 50% { opacity: 0.3; } 100% { opacity: 1.0; }',
    # the announcement drops in: two identical copies, alternated by the script (an animation replays only when its name changes)
    'mvpop1': '0% { opacity: 0.0; transform: translatey(-28px); } 55% { opacity: 1.0; transform: translatey(5px); } 100% { opacity: 1.0; transform: translatey(0px); }',
    'mvpop2': '0% { opacity: 0.0; transform: translatey(-28px); } 55% { opacity: 1.0; transform: translatey(5px); } 100% { opacity: 1.0; transform: translatey(0px); }',
}


def build(out, art=True):
    D = os.path.join(out, 'panorama/images/custom_game/mv'); os.makedirs(D, exist_ok=True)
    if art:
        art_common(D); art_objective(D); art_overhaul(D); art_o2(D); art_fly(D); art_board(D)
        for f in os.listdir(D):
            if RETIRED.match(f): os.remove(os.path.join(D, f))
    h = panorama.Hud(img_url=IMG, img_dir=D, place_prefix='q')
    R = h.rule
    url = lambda n: 'url("%s%s.png")' % (IMG, n)
    cnt = [0]; pics = {}

    def pin(x=None, y=0, w=None, hh=None, right=None, center=False, off=0, **more):
        """a class that pins a box: from the left (x), the right edge (right), or centred (+ off px to the right)"""
        cnt[0] += 1; c = 'q%d' % cnt[0]
        p = dict(width='%dpx' % w, height='%dpx' % hh)
        if center:
            p['horizontal_align'] = 'center'
            if off: p['margin_left'] = '%dpx' % off
        elif right is not None: p['horizontal_align'] = 'right'; p['margin_right'] = '%dpx' % right
        else: p['margin_left'] = '%dpx' % (x or 0)
        p['margin_top'] = '%dpx' % y
        p.update(more)
        R('.' + c, **p)
        return c

    def pic(name):
        if name not in pics:
            pics[name] = 'i_' + name; R('.i_' + name, background_image=url(name))
        return pics[name]

    def img(name, x, y, w, hh, cls=''):
        return P(None, ' '.join(c for c in ('Pic', cls, pic(name), pin(x, y, w, hh)) if c))

    def lab(id_, x, y, w, hh, size, color=CREAM, align='left', cls='', **more):
        c = pin(x, y, w, hh, font_size='%dpx' % size, color=HEXC(color), text_align=align, **more)
        return P(id_, (cls + ' ' + c).strip(), tag='Label', extra='text="{s:v}"')

    BLINK = dict(animation_name='mvblink', animation_iteration_count='infinite')
    R('.HudWrap', width='100%', height='100%')
    R('.Screen', width='100%', height='1080px')
    # (no white-space here: pass 2's `white-space: nowrap` is in no HUD known to load clean; every Label is sized for its text)
    R('.Screen Label', font_family=FONT, font_weight='bold', color=HEXC(CREAM), text_shadow='1px 1px 2px 2.0 #000000')
    R('.Pic', background_size='100% 100%', background_repeat='no-repeat')
    R('.Clip', overflow='clip')
    R('.NoClip', overflow='noclip')
    R('.Full', width='100%', height='1080px')
    # every show / hide is an opacity change (hud.md); `show` and `on` only ever appear together with a panel class
    R('.Box', opacity='0', transition_property='opacity', transition_duration='0.25s')
    R('.Box.show', opacity='1')
    for nm, body_ in KEYFRAMES.items(): h.raw("@keyframes '%s' { %s }" % (nm, body_))
    body = []

    # ---------------------------------------------------------------- objective strip (top centre, DoD style) + capture ring
    # bars switch one picture per step (frames()): no sliding fill, no clipping track
    TX = OBJ_W - 100
    kids = [img('pl_obj', 0, 0, OBJ_W, OBJ_TAB_Y + 30),
            lab('mv_tk_t', 8, 20, 92, 40, 32, TCOL, 'center', 'Tk'), lab('mv_tk_ct', TX, 20, 92, 40, 32, CTCOL, 'center', 'Tk'),
            P('mv_tkbar_t', 'Pic TkT ' + pic('tk_t_20') + ' ' + pin(12, 62, 84, 8)),
            P('mv_tkbar_ct', 'Pic TkCT ' + pic('tk_ct_20') + ' ' + pin(TX + 4, 62, 84, 8)),
            img('obj_me', 8, 92, 92, 12, 'ObjMe ObjMeT'), img('obj_me', TX, 92, 92, 12, 'ObjMe ObjMeCT'),
            lab('mv_phase', (OBJ_W - 220) // 2, OBJ_TAB_Y + 5, 112, 22, 15, CREAM, 'right', 'Phase', letter_spacing='1px'),     # (o2: ROUND OVER fits)
            lab('mv_clock', OBJ_W // 2 + 8, OBJ_TAB_Y + 3, 96, 26, 20, CREAM, 'left', letter_spacing='1px')]
    R('.Tk.bleed', color=HEXC(RED), animation_duration='0.9s', **BLINK)
    for n in range(21):
        R('.TkT.w%d' % n, background_image=url('tk_t_%d' % n)); R('.TkCT.w%d' % n, background_image=url('tk_ct_%d' % n))
    R('.ObjMe', opacity='0')
    R('.Obj.me_t .ObjMeT', opacity='1'); R('.Obj.me_ct .ObjMeCT', opacity='1')
    R('.Phase.ph_prep', color=HEXC(AMBER)); R('.Phase.ph_battle', color=HEXC(CREAM)); R('.Phase.ph_end', color=HEXC(RED))
    # one transparent OBJ_W x OBJ_H panel per flag: its badge cell in the strip, its big capture ring under the tab (shown by `here`)
    R('.FlagBg', background_image=url('fb_n'))
    for o in ('n', 't', 'ct'): R('.Flag.own_%s .FlagBg' % o, background_image=url('fb_' + o))
    R('.FlagRing', opacity='1'); R('.Flag.cap0 .FlagRing', opacity='0')
    for o in ('t', 'ct'):
        for n in range(1, 11): R('.Flag.capt_%s.cap%d .FlagRing' % (o, n), background_image=url('fr_%s_%d' % (o, n)))
    R('.CapRing', background_image=url('ring_n'))
    for o in ('t', 'ct'):
        for n in range(1, 11): R('.Flag.capt_%s.cap%d .CapRing' % (o, n), background_image=url('ring_%s_%d' % (o, n)))
    for c in ('FlagWarn', 'FlagHere', 'CapBox', 'CapWarn'): R('.' + c, opacity='0', transition_property='opacity', transition_duration='0.2s')
    R('.Flag.contest .FlagWarn', opacity='1', animation_duration='0.7s', **BLINK)
    R('.Flag.contest .CapWarn', opacity='1')
    R('.Flag.here .FlagHere', opacity='1'); R('.Flag.here .CapBox', opacity='1')
    R('.FSt.fs_t', color=HEXC(TCOL)); R('.FSt.fs_ct', color=HEXC(CTCOL)); R('.FSt.fs_dim', color=HEXC(GREY))
    R('.FSt.fs_warn', color=HEXC(RED), animation_duration='0.8s', **BLINK)
    for i, (l, name) in enumerate(FLAGS):
        x0 = OBJ_X0 + i * OBJ_CELL
        slot = P(None, pin(x0, 0, OBJ_CELL, OBJ_BAR), [
            P(None, 'Pic FlagBg ' + pin(7, 6, 60, 60)), img('fr_track', 7, 6, 60, 60),
            P(None, 'Pic FlagRing ' + pin(7, 6, 60, 60)), img('fl_l_' + l, 7, 6, 60, 60),
            img('fr_warn', 7, 6, 60, 60, 'FlagWarn'), img('fr_here', 7, 6, 60, 60, 'FlagHere'),
            img('fn_' + l, 0, 68, OBJ_CELL, 14),
            lab('mv_fst_' + l, 0, 84, OBJ_CELL, 16, 11, CREAM, 'center', 'FSt')])          # (o2: no letter-spacing: BLOCKED 1/2 fits 74 px)
        capbox = P(None, 'CapBox ' + pin((OBJ_W - 160) // 2, OBJ_CAP_Y, 160, 116), [
            P(None, 'Pic CapRing ' + pin(38, 0, 84, 84)), img('cap_core_' + l, 38, 0, 84, 84),
            img('cap_name_' + l, 0, 90, 160, 24), img('cap_contest', 0, 90, 160, 24, 'CapWarn')])
        kids.append(P('mv_flag_' + l, 'Flag ' + pin(0, 0, OBJ_W, OBJ_H), [slot, capbox]))
    body.append(P('mv_obj', 'Box Obj ' + pin(None, OBJ_Y, OBJ_W, OBJ_H, center=True), kids))
    # ---------------------------------------------------------------- event feed (HUD additions): top right, under CS2's kill feed
    R('.Feed', background_image=url('feed_n'), background_size='100% 100%', padding='0px 16px 0px 0px', font_size='18px', text_align='right',
      color=HEXC(CREAM), letter_spacing='0.5px', text_shadow='0px 0px 4px 2.0 #000000e0')
    R('.Feed.feed_good', color=HEXC(FEED_GOOD), background_image=url('feed_good'))
    R('.Feed.feed_bad', color=HEXC(FEED_BAD), background_image=url('feed_bad'))
    for k in range(1, 4):
        body.append(P('mv_feed_%d' % k, 'Box Feed ' + pin(None, FEED_Y + (k - 1) * FEED_DY, FEED_W, FEED_H, right=24),
                      tag='Label', extra='text="{s:v}"'))

    # ---------------------------------------------------------------- briefing card (lobby), role card (right), help popup (right)
    # overhaul 4 (playtest of mv-1.0.1: "ROUND 1" lay over the role card in the middle of the screen): a compact card under the
    # centre band and above CS2's chat on 4:3 (y 600). Left: the class, the weapon, the class picker; right: the countdown, the deploy point.
    body.append(P('mv_brief', 'Box ' + pin(None, BRIEF_Y, BRIEF_W, BRIEF_H, center=True), [
        img('pl_brief', 0, 0, BRIEF_W, BRIEF_H),
        lab('mv_brief_role', 20, 8, 320, 44, 34, AMBER, 'left', letter_spacing='2px'),
        lab('mv_brief_l1', 22, 54, 320, 26, 20, CREAM, 'left', letter_spacing='0.5px'),
        lab('mv_brief_l2', 22, 90, 320, 22, 15, GREY, 'left', letter_spacing='1px'),
        lab('mv_brief_count', 350, 12, 274, 38, 26, AMBER, 'center', letter_spacing='1px'),
        lab('mv_brief_spawn', 344, 62, 282, 24, 17, CREAM, 'center', letter_spacing='0.5px')]))
    # right column, under the event feed; 360 wide so it clears the briefing card on 4:3 (1440: brief 400-1040, info 1060-1420)
    body.append(P('mv_info', 'Box ' + pin(None, 290, INFO_W, 330, right=20), [
        img('pl_info', 0, 0, INFO_W, 330), lab('mv_info_title', 24, 6, INFO_W - 40, 34, 25, GREEN, 'left', letter_spacing='2px')] +
        [lab('mv_info_l%d' % k, 22, 58 + (k - 1) * 42, INFO_W - 40, 26, 19, CREAM) for k in range(1, 6)] +
        [lab('mv_info_foot', 22, 292, INFO_W - 40, 24, 16, GREY)]))
    # !help / !controls pages (overhaul 1): a compact card in the same place, 380 wide (1440: 1040-1420, touching the briefing card)
    body.append(P('mv_help', 'Box ' + pin(None, 290, HELP_W, HELP_H, right=20), [
        img('pl_help', 0, 0, HELP_W, HELP_H), lab('mv_help_title', 24, 6, HELP_W - 70, 30, 22, GREEN, 'left', letter_spacing='2px')] +
        [lab('mv_help_l%d' % k, 20, 48 + (k - 1) * 30, HELP_W - 36, 26, 18, CREAM) for k in range(1, 6)] +
        [lab('mv_help_foot', 20, HELP_H - 30, HELP_W - 36, 22, 15, GREY)]))
    # ---------------------------------------------------------------- class popup (overhaul 2): bottom centre, never clipped
    # (playtest: the class card in the right column cut its lines off). hl1..hl6 light the line of the reader's own class.
    R('.ClsHl', opacity='0')
    for k in range(1, CLS_LINES + 1): R('.Cls.hl%d .ClsHl%d' % (k, k), opacity='1')
    body.append(P('mv_cls', 'Box Cls ' + pin(None, CLS_Y, CLS_W, CLS_H, center=True), [
        img('pl_cls', 0, 0, CLS_W, CLS_H), lab('mv_cls_title', 28, 7, CLS_W - 56, 32, 24, GREEN, 'left', letter_spacing='2px')] +
        [img('cls_hl', 14, CLS_LY + (k - 1) * CLS_DY - 1, CLS_W - 28, CLS_DY - 1, 'ClsHl ClsHl%d' % k) for k in range(1, CLS_LINES + 1)] +
        [lab('mv_cls_l%d' % k, 28, CLS_LY + (k - 1) * CLS_DY, CLS_W - 56, CLS_DY - 2, 20, CREAM) for k in range(1, CLS_LINES + 1)] +
        [lab('mv_cls_foot', 24, CLS_H - 32, CLS_W - 48, 24, 16, GREY, 'center', letter_spacing='0.5px')]))
    # ---------------------------------------------------------------- missile tone box (overhaul 2): SEEKER / LOCK over the crosshair
    R('.Msl.ms_seek .MslBg', background_image=url('msl_seek')); R('.Msl.ms_lock .MslBg', background_image=url('msl_lock'))
    R('.Msl.ms_seek .MslTxt', color=HEXC(AMBER)); R('.Msl.ms_lock .MslTxt', color=HEXC((255, 244, 236)), animation_duration='0.5s', **BLINK)
    body.append(P('mv_msl', 'Box Msl ' + pin(None, MSL_Y, MSL_W, MSL_H, center=True), [
        P(None, 'Pic MslBg ' + pic('msl_seek') + ' ' + pin(0, 0, MSL_W, MSL_H)),
        lab('mv_msl_txt', 20, 4, MSL_W - 40, 24, 18, AMBER, 'center', 'MslTxt', letter_spacing='3px')]))
    # ---------------------------------------------------------------- banner, announcement, toast, prompt, hold
    body.append(P('mv_banner', 'Box ' + pin(None, 300, 640, 100, center=True), [
        img('pl_banner', 0, 0, 640, 100),
        lab('mv_banner_title', 0, 8, 640, 54, 44, AMBER, 'center', letter_spacing='4px'),
        lab('mv_banner_sub', 0, 62, 640, 28, 21, CREAM, 'center', letter_spacing='1px')]))
    # the announcement: captures, losses, phases, last tickets. Tone (good / bad as this player sees it, neutral, warn), the side's
    # emblem or a flag badge, and a drop-in that replays (pop1 / pop2 alternate)
    R('.AnTone', opacity='1')
    for nm in ('good', 'bad', 'neutral', 'warn'): R('.Ann.an_%s .AnTone' % nm, background_image=url('an_' + nm))
    for tm in ('t', 'ct', 'n'):
        R('.Ann.bd_%s .AnEm' % tm, background_image=url('em_' + tm))
        for l, _ in FLAGS: R('.Ann.bd_%s.ltr_%s .AnLtr' % (tm, l), opacity='1', background_image=url('an_l_%s_%s' % (tm, l)))
    R('.AnLtr', opacity='0')
    R('.Ann.an_good .AnTitle', color=HEXC(FEED_GOOD)); R('.Ann.an_bad .AnTitle', color=HEXC(FEED_BAD))
    R('.Ann.an_neutral .AnTitle', color=HEXC(AMBER)); R('.Ann.an_warn .AnTitle', color=HEXC(RED))
    R('.Ann.pop1 .AnBody', animation_name='mvpop1', animation_duration='0.45s')
    R('.Ann.pop2 .AnBody', animation_name='mvpop2', animation_duration='0.45s')
    body.append(P('mv_announce', 'Box Ann ' + pin(None, ANN_Y, ANN_W, ANN_H, center=True), [
        P(None, 'AnBody ' + pin(0, 0, ANN_W, ANN_H), [
            img('pl_ann', 0, 0, ANN_W, ANN_H), P(None, 'Pic AnTone ' + pin(0, 0, ANN_W, ANN_H)),
            P(None, 'Pic AnEm ' + pin(34, 18, 96, 96)), P(None, 'Pic AnLtr ' + pin(34, 18, 96, 96)),
            lab('mv_an_title', 140, 18, ANN_W - 150, 50, 36, CREAM, 'center', 'AnTitle', letter_spacing='2px', text_shadow='0px 2px 6px 2.5 #000000'),
            lab('mv_an_sub', 140, 76, ANN_W - 150, 32, 22, CREAM, 'center', letter_spacing='1px')])]))
    body.append(P('mv_toast', 'Box ' + pin(None, 680, 560, 52, center=True), [
        img('pl_toast', 0, 0, 560, 52), lab('mv_toast_text', 10, 9, 540, 34, 24, AMBER, 'center', letter_spacing='1px')]))
    body.append(P('mv_prompt', 'Box ' + pin(None, 612, 480, 46, center=True), [
        img('pl_prompt', 0, 0, 480, 46), lab('mv_prompt_text', 10, 7, 460, 32, 24, (255, 255, 255), 'center')]))
    for n in range(21): R('.HoldFill.p%d' % n, background_image=url('hold_%d' % n))
    body.append(P('mv_hold', 'Box ' + pin(None, 556, 320, 42, center=True), [          # ends y 598: clear of the 4:3 chat box (y 600)
        img('pl_hold', 0, 0, 320, 42), lab('mv_hold_text', 10, 3, 300, 22, 16, AMBER, 'center', letter_spacing='2px'),
        P('mv_hold_bar', 'Pic HoldFill ' + pic('hold_0') + ' ' + pin(30, 27, 260, 8))]))
    # ---------------------------------------------------------------- status box (left, under CS2's radar)
    # (overhaul 4, item 9: one line, "RIFLEMAN  M16A1"; the three status lines are gone)
    body.append(P('mv_status', 'Box ' + pin(24, 336, TAG_W, TAG_H), [
        img('pl_status', 0, 0, TAG_W, TAG_H), lab('mv_st_role', 14, 5, TAG_W - 22, 22, 16, AMBER, 'left', letter_spacing='0.5px')]))
    # ---------------------------------------------------------------- gun box (bottom right): name, belt (HUD addition), heat
    for n in range(11): R('.HeatFill.ht%d' % n, background_image=url('heat_%d' % n))
    R('.GunHot', opacity='0')
    R('.Gun.hot .GunHot', opacity='1', animation_duration='0.5s', **BLINK)
    body.append(P('mv_gun', 'Box Gun ' + pin(None, 880, 300, GUN_H, right=24), [
        img('pl_gun', 0, 0, 300, GUN_H), img('gun_hot', 0, 0, 300, GUN_H, 'GunHot'),      # the red overlay under the text, not over it
        lab('mv_gun_name', 18, 8, 264, 28, 22, AMBER, 'left', letter_spacing='1px'),
        lab('mv_gun_ammo', 18, 38, 150, 22, 17, CREAM, 'left', letter_spacing='1px'),
        P('mv_gun_heat', 'Pic HeatFill ' + pic('heat_0') + ' ' + pin(64, 72, 220, 14))]))

    # ---------------------------------------------------------------- helicopter instruments
    # gunner / rider: the dash (horizon, radar altimeter, airframe). Pilot: the helmet sight (overhaul 1) and no dash: a conformal pitch
    # ladder, IAS / radar altitude boxes, VSI, torque / rotor rpm / collective, slip ball, hover hold and view lamps, warning lamps
    R('.Rot', background_size='100% 100%', transition_property='transform', transition_duration='0.12s')
    for n in range(72): R('.Rot.a%d' % n, transform='rotateZ(%ddeg)' % (n * 5))
    # signed needle steps for the horizon's roll (x0..x72 = -180..+180, x36 level; the board's x names): a needle that swings through
    # level never crosses the 0 / 360 seam, which the 0.12 s transform transition would spin a full turn round (fix pass 16 Dec)
    for n in range(73): R('.Rot.x%d' % n, transform='rotateZ(%ddeg)' % ((n - 36) * 5))
    # horizon: one round picture per pitch step inside the rolling panel; heading tape: one window picture per heading step
    for n in range(21): R('.AiPitch.pit%d' % n, background_image=url('ai_%d' % n))
    for n in range(72): R('.Tape.h%d' % n, background_image=url('tape_%d' % n))
    for n in range(21): R('.HpFill.hp%d' % n, background_image=url('hp_%d' % n))
    R('.RtbOn', opacity='0'); R('.RtbOn.on', opacity='1', animation_duration='0.6s', **BLINK)
    R('.Seat.me', color=HEXC(AMBER))
    R('.PilotOnly', opacity='1', transition_property='opacity', transition_duration='0.2s')
    R('.Fly.seat_pilot .PilotOnly', opacity='1')
    R('.Fly.seat_gunner .PilotOnly', opacity='0'); R('.Fly.seat_rider .PilotOnly', opacity='0')
    R('.Dash', opacity='1', transition_property='opacity', transition_duration='0.2s'); R('.Fly.seat_pilot .Dash', opacity='0')
    glow = dict(text_shadow='0px 0px 5px 1.5 #58e07a90')

    def gauge(i, face, needle_id, needle_pic, txt_id=None, pilot=True):
        k = [img(face, 0, 0, G, G)]
        if txt_id: k.append(lab(txt_id, G // 2 - 25, G // 2 - 36, 50, 22, 17, PHOS, 'center', **glow))
        k += [P(needle_id, 'Rot ' + pic(needle_pic) + ' ' + pin(0, 0, G, G)), img('g_bezel', 0, 0, G, G)]
        g = P(None, ('PilotOnly ' if pilot else '') + pin(GX[i], GY, G, G), k)
        return [img('g_blank', GX[i], GY, G, G), g] if pilot else [g]      # gunner / rider see a cover plate, not an empty hole
    horizon = P(None, pin(GX[1], GY, G, G), [
        P('mv_ai_roll', 'Rot ' + pin(0, 0, G, G), [
            P('mv_ai_pitch', 'Pic AiPitch ' + pic('ai_10') + ' ' + pin(0, 0, G, G)),
            img('ai_ptr', 0, 0, G, G)]),
        img('g_bezel_ai', 0, 0, G, G)])
    dash = P(None, 'Dash ' + pin(None, 792, 716, 200, center=True), [
        img('dash', 0, 0, 716, 200),
        P('mv_heli_hp', 'Pic HpFill ' + pic('hp_20') + ' ' + pin(HPX, 16, 220, 14)),
        P('mv_rtb', 'Pic RtbOn ' + pic('rtb_on') + ' ' + pin(RTBX, 10, 64, 26)),
        P(None, 'PilotOnly ' + pin(RKX, 10, 140, 26), [lab('mv_rkt_txt', 0, 1, 140, 24, 19, PHOS, 'center', letter_spacing='2px', **glow)])] +
        gauge(0, 'g_asi', 'mv_n_asi', 'g_needle', 'mv_spd_txt') + [horizon] +
        gauge(2, 'g_alt', 'mv_n_alt', 'g_needle', 'mv_alt_txt', pilot=False) + gauge(3, 'g_vsi', 'mv_n_vsi', 'g_needle_vsi'))
    tape = P(None, pin(None, 190, TAPE_WIN + 24, 86, center=True), [
        P('mv_hdg', 'Pic Tape ' + pic('tape_0') + ' ' + pin(12, 12, TAPE_WIN, TAPE_H)),
        img('tape_frame', 0, 0, TAPE_WIN + 24, 86),
        lab('mv_hdg_txt', (TAPE_WIN + 24) // 2 - 36, TAPE_H + 23, 72, 26, 21, AMBER, 'center', letter_spacing='2px')])
    crew = P(None, pin(None, 640, 280, 196, right=24), [img('pl_crew', 0, 0, 280, 196)] +
             [lab('mv_seat_%d' % k, 16, 40 + (k - 1) * 25, 250, 23, 17, CREAM, 'left', 'Seat') for k in range(1, 7)])
    info = P('mv_fly_info', pin(None, 758, 700, 26, center=True, font_size='19px', color=HEXC(AMBER), text_align='center', letter_spacing='1px'), tag='Label', extra='text="{s:v}"')
    # -- the helmet sight. Roll: x0..x143 = rotateZ((N - 72) x 2.5deg), signed so level flight never crosses the 0 / 360 seam (the
    #    transition would spin the ladder a full turn: fix pass 16 Dec; class names shared with the board / sights). Pitch: y0..y70 = the
    #    ladder moved (N - 35) x HMD_PPD px (N = 35 - pitch in Source degrees, nose up = horizon down), conformal at FOCAL 720. hide: the
    #    camera looks further up / down than the ladder reaches. Bank: a fixed scale over the centre and a pointer turned by the bank
    #    (the cockpit view does not roll, so the ladder stays level with the world there and the bank reads off this scale)
    R('.Hmd', opacity='0', transition_property='opacity', transition_duration='0.2s'); R('.Fly.seat_pilot .Hmd', opacity='1')
    R('.HmRoll', transition_property='transform', transition_duration='0.1s', transition_timing_function='linear')
    for n in range(HMD_ROLL_STEPS): R('.HmRoll.x%d' % n, transform='rotateZ(%gdeg)' % ((n - HMD_ROLL_STEPS // 2) * 360.0 / HMD_ROLL_STEPS))
    R('.HmLadder', background_image=url('hm_ladder'), transition_property='transform', transition_duration='0.1s', transition_timing_function='linear')
    for n in range(2 * HMD_PITCH + 1): R('.HmLadder.y%d' % n, transform='translatey(%.1fpx)' % ((n - HMD_PITCH) * HMD_PPD))
    R('.HmLadder.hide', opacity='0')
    R('.VsiPtr', transition_property='transform', transition_duration='0.15s')
    for n in range(21): R('.VsiPtr.p%d' % n, transform='translatey(%dpx)' % ((10 - n) * 11))
    for nm, cls in (('tq', 'TqFill'), ('nr', 'NrFill'), ('col', 'ColFill')):
        for n in range(21): R('.%s.w%d' % (cls, n), background_image=url('%s_%d' % (nm, n)))
    R('.SlipBall', transition_property='transform', transition_duration='0.15s')
    for n in range(21): R('.SlipBall.p%d' % n, transform='translatex(%dpx)' % ((n - 10) * 6))
    R('.HmHold', opacity='0'); R('.HmHold.on', opacity='1')
    R('.HmView.v_cockpit', background_image=url('hm_v_cockpit')); R('.HmView.v_chase', background_image=url('hm_v_chase'))
    R('.HmWarn', background_image=url('hm_warn'), background_size='100% 100%', opacity='0', text_shadow='0px 0px 0px 0.0 #00000000')
    R('.HmWarn.on', opacity='1', animation_duration='0.7s', **BLINK)
    hmt = dict(text_shadow='0px 0px 3px 3.0 #000000d0')
    C2 = HMD_W // 2
    hmd = P(None, 'Hmd ' + pin(None, 0, HMD_W, 1080, center=True), [
        P('mv_hm_roll', 'HmRoll ' + pin(C2 - 460, 80, 920, 920), [P('mv_hm_pitch', 'Pic HmLadder ' + pin(200, 0, 520, 920))]),
        img('hm_bank', C2 - HMD_BANK_R - 30, 540 - HMD_BANK_R - 30, 2 * HMD_BANK_R + 60, 150),
        P('mv_hm_bank', 'Pic HmRoll ' + pic('hm_bank_ptr') + ' ' + pin(C2 - HMD_BANK_R, 540 - HMD_BANK_R, 2 * HMD_BANK_R, 2 * HMD_BANK_R)),
        img('hm_box_ias', C2 - 390, 500, 120, 66), lab('mv_hm_ias', C2 - 390, 518, 120, 46, 32, HUDG, 'center', **hmt),
        img('hm_box_alt', C2 + 270, 500, 120, 66), lab('mv_hm_alt', C2 + 270, 518, 120, 46, 32, HUDG, 'center', **hmt),
        lab('mv_hm_vs', C2 + 270, 570, 120, 24, 17, HUDG, 'right', **hmt),
        P(None, pin(C2 + 400, 420, 36, 240), [img('hm_vsi', 0, 0, 36, 240), P('mv_hm_vsi', 'Pic VsiPtr ' + pic('hm_vsi_ptr') + ' ' + pin(0, 112, 36, 16))]),
        P(None, pin(C2 - 360, 600, 190, 202), [
            img('hm_gauges', 0, 0, 190, 180),
            P('mv_hm_tq', 'Pic TqFill ' + pic('tq_0') + ' ' + pin(24, 22, 18, 130)),
            P('mv_hm_nr', 'Pic NrFill ' + pic('nr_0') + ' ' + pin(84, 22, 18, 130)),
            P('mv_hm_coll', 'Pic ColFill ' + pic('col_0') + ' ' + pin(144, 22, 18, 130)),
            lab('mv_hm_tq_txt', 0, 178, 66, 22, 18, HUDG, 'center', **hmt), lab('mv_hm_nr_txt', 60, 178, 66, 22, 18, HUDG, 'center', **hmt)]),
        P(None, pin(C2 - 240, 292, 480, 30), [lab('mv_hm_warn%d' % (k + 1), k * 163, 0, 154, 30, 17, (30, 6, 4), 'center', 'HmWarn', letter_spacing='1px')
                                             for k in range(3)]),
        P(None, pin(C2 - 85, 716, 170, 30), [img('hm_slip', 0, 0, 170, 30), P('mv_hm_slip', 'Pic SlipBall ' + pic('hm_ball') + ' ' + pin(74, 4, 22, 22))]),
        P(None, pin(C2 - 255, 716, 150, 30), [img('hm_hold_off', 0, 0, 150, 30), P('mv_hm_hold', 'Pic HmHold ' + pic('hm_hold_on') + ' ' + pin(0, 0, 150, 30))]),
        P('mv_hm_view', 'Pic HmView ' + pin(C2 + 105, 716, 150, 30)),
        P(None, pin(C2 - 250, 800, 580, 28), [img('hm_hpframe', 0, 0, 580, 28), P('mv_hm_hp', 'Pic HpFill ' + pic('hp_20') + ' ' + pin(96, 7, 220, 14)),
                                              lab('mv_hm_wpn', 330, 2, 246, 24, 17, HUDG, 'left', letter_spacing='1px', **hmt)])])
    body.append(P('mv_fly', 'Box Fly Full', [hmd, tape, info, dash, crew]))

    # ---------------------------------------------------------------- artillery board
    R('.MCol', overflow='noclip', opacity='0', transition_property='transform', transition_duration='0.08s')
    R('.MCol.on', opacity='1')
    R('.MSq', background_size='100% 100%', overflow='noclip', transition_property='transform', transition_duration='0.08s')
    for n in range(BOARD_STEPS):
        t = int(round((n + 0.5) * STEP - MK / 2))
        R('.MCol.x%d' % n, transform='translatex(%dpx)' % t); R('.MSq.y%d' % n, transform='translatey(%dpx)' % t)
    R('.MCol.sel .MsnSq', background_image=url('m_msn_sel')); R('.MCol.sel .FlSq', background_image=url('m_fl_sel'))
    R('.Cep', background_size='100% 100%', opacity='0'); R('.Cep.on', opacity='1')
    for n in range(CEP_N): R('.Cep.cep%d' % n, background_image=url('cep%d' % n))
    R('.Lamp', opacity='0', transition_property='opacity', transition_duration='0.15s')
    for nm, lab_, col, lx, ly in LAMPS: R('.Board.lay_%s .Lamp_%s' % (nm, nm), opacity='1')
    R('.MCol.Old1.on', opacity='0.62'); R('.MCol.Old2.on', opacity='0.36')

    def mk(id_, kind, extra='', child=None):
        return P(id_, ' '.join(c for c in ('MCol', extra, pin(0, 0, MK, BOARD_PX)) if c),
                 [P(id_ + 'y', 'MSq %sSq %s %s' % (kind.capitalize(), pic('m_' + kind), pin(0, 0, MK, MK)), child)])
    marks = [mk('mv_fl%d' % i, 'fl') for i in range(4)] + [mk('mv_msn%d' % i, 'msn') for i in range(5)] + \
            [mk('mv_imp2', 'imp', 'Old2'), mk('mv_imp1', 'imp', 'Old1'), mk('mv_imp0', 'imp'), mk('mv_gpos', 'gpos'),
             mk('mv_lock', 'lock', child=[P('mv_cep', 'Cep ' + pin(0, 0, MK, MK))]), mk('mv_ret', 'ret')]
    bmap = P(None, 'Pic Clip ' + pic('board') + ' ' + pin(MX, MY, BOARD_PX, BOARD_PX), marks + [img('board_glass', 0, 0, BOARD_PX, BOARD_PX)])
    side = [img('lamp_' + nm, SX + lx, MY + ly, 108, 32, 'Lamp Lamp_' + nm) for nm, lab_, col, lx, ly in LAMPS] + [
        lab('mv_b_gun', SX, MY + 94, 224, 30, 23, AMBER, 'left', letter_spacing='1px'),
        lab('mv_b_shell', SX, MY + 128, 224, 26, 19, CREAM),
        lab('mv_b_range', SX, MY + 174, 224, 28, 21, PHOS), lab('mv_b_grid', SX, MY + 206, 224, 28, 21, PHOS)]
    foot = [lab('mv_b_state', 24, FY + 1, 540, 30, 23, GREEN, 'left', letter_spacing='1px'),
            lab('mv_b_msn', BW - 24 - 300, FY + 4, 300, 26, 19, AMBER, 'right'),
            lab('mv_b_stats', 24, FY + 31, 540, 22, 16, GREY, 'left', letter_spacing='1px')]
    # y 208: under the objective strip and its clock tab (ends y 202) and below CS2's kill feed (ends ~y 190) at every width
    body.append(P('mv_board', 'Box Board ' + pin(None, BOARD_Y, BW, BH, center=True, off=70), [img('pl_board', 0, 0, BW, BH), bmap] + side + foot))

    # ---------------------------------------------------------------- win screen (inside CONQUEST.END_DELAY)
    for nm in ('t', 'ct', 'n'): R('.End.win_%s .EndBand' % nm, background_image=url('end_band_' + nm))
    R('.End.res_win .EndTitle', color=HEXC(FEED_GOOD)); R('.End.res_lose .EndTitle', color=HEXC(FEED_BAD)); R('.End.res_draw .EndTitle', color=HEXC(AMBER))
    R('.EndName.tm_t', color=HEXC(TCOL)); R('.EndName.tm_ct', color=HEXC(CTCOL))
    ends = [img('pl_end', 0, 0, END_W, END_H), P(None, 'Pic EndBand ' + pin(0, 0, END_W, 118)),
            lab('mv_end_title', 120, 10, END_W - 240, 64, 56, CREAM, 'center', 'EndTitle', letter_spacing='8px', text_shadow='0px 2px 8px 2.5 #000000'),
            lab('mv_end_sub', 120, 74, END_W - 240, 30, 21, CREAM, 'center', letter_spacing='2px')]
    for x0, tm, col in ((24, 't', TCOL), (END_W - 324, 'ct', CTCOL)):
        ends += [lab('mv_end_tk_' + tm, x0 + 90, 146, 100, 30, 26, col, 'center'), lab('mv_end_fl_' + tm, x0 + 196, 146, 80, 30, 26, col, 'center')]
    for k in range(1, 6):
        y = 218 + (k - 1) * 34 + 3
        ends += [lab('mv_end_n%d' % k, 40, y, 420, 28, 19, CREAM, 'left', 'EndName'), lab('mv_end_k%d' % k, 480, y, 100, 28, 19, CREAM, 'center'),
                 lab('mv_end_c%d' % k, 590, y, 80, 28, 19, CREAM, 'center')]
    ends.append(lab('mv_end_foot', 24, END_H - 34, END_W - 48, 26, 17, GREY, 'center', letter_spacing='1px'))
    body.append(P('mv_end', 'Box End ' + pin(None, END_Y, END_W, END_H, center=True), ends))

    # ---------------------------------------------------------------- shared sights: centre crosshair + projected marks
    # Three nested panels per mark (mg_trenchwarfare 60_air placeSight): x step (.SCol xN), y step (.SRow yN), art (.SArt: P_<kind>,
    # far = dim, edge + dN = an arrow on the screen edge turned N x 45 degrees). The class names are the board's x / y names.
    S = SIGHT
    R('.SightLayer', width='100%', height='1080px')
    R('.Xhair', opacity='0', background_size='100% 100%', background_repeat='no-repeat')
    for st in ('show', 'hot', 'limit'): R('.Xhair.xh_' + st, opacity='1', background_image=url('xh_' + st))
    R('.SCol', width=px(SB), height='1080px', horizontal_align='center', opacity='0', overflow='noclip noclip',
      transition_property='transform', transition_duration='0.06s', transition_timing_function='linear')
    R('.SCol.on', opacity='1')
    R('.SRow', width=px(SB), height=px(SB), margin_top=px(540 - SB // 2), overflow='noclip noclip',
      transition_property='transform', transition_duration='0.06s', transition_timing_function='linear')
    for k in range(2 * S['NX']): R('.SCol.x%d' % k, transform='translatex(%dpx)' % ((k - S['NX']) * S['STEP']))
    for k in range(2 * S['NY'] + 1): R('.SRow.y%d' % k, transform='translatey(%dpx)' % ((k - S['NY']) * S['STEP']))
    R('.SArt', width=px(SB), height=px(SB), background_size='100% 100%', background_repeat='no-repeat')
    for k in PIPS: R('.SArt.P_' + k, background_image=url('pip_' + k))
    R('.SArt.far', opacity='0.45')
    R('.SArt.P_gun.edge', background_image=url('pip_edge')); R('.SArt.P_rkt.edge', background_image=url('pip_edge_rkt'))
    R('.SArt.P_msl.ms_seek', background_image=url('pip_msl_seek')); R('.SArt.P_msl.ms_lock', background_image=url('pip_msl_lock'))
    R('.SArt.P_msl.edge', background_image=url('pip_edge_msl'))       # (after ms_*: the same weight, the later rule wins)
    for k in range(8): R('.SArt.edge.d%d' % k, transform='rotateZ(%ddeg)' % (k * 45))
    marks_ = [P('mv_xhair', 'Xhair ' + pin(None, 540 - 36, 72, 72, center=True))]
    for k in PIPS + ('msl',): marks_.append(P('mv_p' + k, 'SCol', [P('mv_p%sy' % k, 'SRow', [P('mv_p%sa' % k, 'SArt P_' + k)])]))
    body.append(P(None, 'SightLayer', marks_))

    body.append(h.preload(NAME, slides=SLIDES, radar=False, icon=True, prefix='MvPre'))
    h.hide_with_scoreboard('Box'); h.hide_with_scoreboard('SightLayer')
    dyn = r'^(show|on|me|hot|bleed|contest|here|sel|far|edge|own_\w+|capt_\w+|cap\d+|p\d+|w\d+|a\d+|h\d+|d\d+|pit\d+|hp\d+|ht\d+|x\d+|y\d+|cep\d+|' \
          r'lay_\w+|seat_\w+|feed_\w+|xh_\w+|pop\d|an_\w+|bd_\w+|ltr_\w+|win_\w+|res_\w+|tm_\w+|fs_\w+|ph_\w+|me_\w+|v_\w+|hl\d+|ms_\w+|aid_\w+)$'
    xp, cp = h.write(out, NAME, P(None, 'Screen', body), dynamic=dyn)
    return h, xp, cp


# ================================================================ the contract (docs/SCRIPT.md) and out/hud.json
def o2_rows():
    """overhaul 2's panel rows (docs/HUD.md between HUD-O2-BEGIN / HUD-O2-END, the same columns as SCRIPT.md's table): built and
    checked like the contract; the script is only told about them (out/hud.json ids) once docs/SCRIPT.md lists them too, because
    test/mock.mjs reads its contract from SCRIPT.md alone and throws on a panel it does not list."""
    p = os.path.join(HERE, '..', 'docs', 'HUD.md')
    if not os.path.exists(p): return ''
    m = re.search(r'HUD-O2-BEGIN[^\n]*\n(.*?)<!-- HUD-O2-END', open(p, encoding='utf-8').read(), re.S)
    return m.group(1) if m else ''


def contract(o2=True):
    p = os.path.join(HERE, '..', 'docs', 'SCRIPT.md')
    if not os.path.exists(p): return None
    md = open(p, encoding='utf-8').read()
    m = re.search(r'HUD-CONTRACT-BEGIN[^\n]*\n(.*?)<!-- HUD-CONTRACT-END', md, re.S)
    if not m: return None
    rows = m.group(1)
    m2 = re.search(r'HUD-ADDITIONS-BEGIN[^\n]*\n(.*?)<!-- HUD-ADDITIONS-END', md, re.S)    # "HUD additions (pass 1)": built too
    if m2: rows += '\n' + m2.group(1)
    if o2: rows += '\n' + o2_rows()
    c = {}
    for line in rows.split('\n'):
        f = [s.strip() for s in line.split('|')]
        if len(f) < 5 or not f[1].startswith('mv_'): continue
        e = c.setdefault(f[1], dict(text=False, classes=[], swaps=[]))
        if f[2] == 'text': e['text'] = True; continue
        grp = []
        for part in [s.strip() for s in f[3].split(',') if s.strip()]:
            r = re.match(r'^([a-z_]+?)(\d+)\.\.\1(\d+)$', part)
            grp += ['%s%d' % (r.group(1), i) for i in range(int(r.group(2)), int(r.group(3)) + 1)] if r else [part]
        e['classes'] += grp
        if f[2] == 'swap': e['swaps'].append(grp)
    return c


def check_contract(xp, cp):
    """ids and classes against docs/SCRIPT.md; returns (problems, contract)"""
    con = contract()
    if con is None: return ['docs/SCRIPT.md has no HUD contract table'], None
    xml = open(xp, encoding='utf-8').read(); css = open(cp, encoding='utf-8').read()
    ids = re.findall(r'<(\w+) id="([^"]+)"[^>]*>', xml)
    idset = set(i for _, i in ids); tags = dict((i, t) for t, i in ids)
    prob = ['contract id missing from the layout: ' + i for i in con if i not in idset]
    prob += ['layout id not in the contract: ' + i for i in sorted(idset) if i not in con]
    cls_css = set(re.findall(r'\.([A-Za-z_][\w-]*)', css))
    for i, e in con.items():
        if i not in idset: continue
        if e['text'] and (tags[i] != 'Label' or not re.search(r'id="%s"[^>]*text="\{s:v\}"' % re.escape(i), xml)): prob.append('%s must be a Label with text="{s:v}"' % i)
        for c in e['classes']:
            if c not in cls_css: prob.append('%s: class %s has no css rule' % (i, c))
    return prob, con


def write_hud_json(con, n_ids):
    p = os.path.join(HERE, '..', 'out', 'hud.json')
    old = json.load(open(p)) if os.path.exists(p) else {}
    data = {k: v for k, v in old.items() if k == 'apache'}            # keep what another tool put there for the script
    data.update(board_steps=BOARD_STEPS, board_ext=BOARD_EXT, board_px=BOARD_PX, board_step_px=STEP, cep_step=CEP_STEP, cep_n=CEP_N,
                needle_steps=72, needle_deg=5, heading_steps=72, pitch_steps=21, pitch_deg_per_step=2, pitch_level=10,
                hold_steps=21, ticket_steps=21, cap_steps=11, hp_steps=21, heat_steps=11, seats=6, missions=5, flashes=4, impacts=3,
                sight=dict(SIGHT), hmd=dict(pitch=HMD_PITCH, roll_steps=HMD_ROLL_STEPS, ppd=round(HMD_PPD, 4), bar_steps=20, vsi_steps=21, slip_steps=21),
                help_lines=5, end_rows=5, panel_ids=n_ids, layout=NAME)
    if con:
        script = contract(o2=False) or {}
        held = sorted(i for i in con if i not in script)              # overhaul 2 rows SCRIPT.md does not list yet (o2_rows())
        con = {i: e for i, e in con.items() if i in script}
        data['ids_pending'] = held
        data['ids'] = sorted(con)
        data['text_ids'] = sorted(i for i, e in con.items() if e['text'])
        data['swap_counts'] = {i: [len(g) for g in e['swaps']] for i, e in con.items() if e['swaps']}
    json.dump(data, open(p, 'w'), indent=1)
    return p


def cfg_problems():
    """src/02_cfg_hud.js must carry the same sight grid and ladder steps as this generator"""
    p = os.path.join(HERE, '..', 'src', '02_cfg_hud.js')
    if not os.path.exists(p): return ['src/02_cfg_hud.js is missing (CONFIG.HUDCFG.SIGHT / HMD)']
    js = open(p, encoding='utf-8').read(); prob = []
    m = re.search(r'SIGHT\s*=\s*\{([^}]*)\}', js)
    if not m: return ['src/02_cfg_hud.js has no CONFIG.HUDCFG.SIGHT = { ... }']
    for k, v in SIGHT.items():
        q = re.search(r'\b%s:\s*(-?[\d.]+)' % k, m.group(1))
        if not q or float(q.group(1)) != float(v): prob.append('02_cfg_hud.js SIGHT.%s is %s, the HUD is built for %s' % (k, q.group(1) if q else 'missing', v))
    m = re.search(r'HMD\s*=\s*\{([^}]*)\}', js)
    for k, v in (('PITCH', HMD_PITCH), ('ROLL_STEPS', HMD_ROLL_STEPS)):
        q = re.search(r'\b%s:\s*(\d+)' % k, m.group(1)) if m else None
        if not q or int(q.group(1)) != v: prob.append('02_cfg_hud.js HMD.%s differs from mv_hud.py (%s)' % (k, v))
    m = re.search(r'CLS\s*=\s*\{([^}]*)\}', js)                   # overhaul 2: the class popup's line count and length
    for k, v in (('LINES', CLS_LINES), ('CHARS', CLS_CHARS)):
        q = re.search(r'\b%s:\s*(\d+)' % k, m.group(1)) if m else None
        if not q or int(q.group(1)) != v: prob.append('02_cfg_hud.js CLS.%s differs from mv_hud.py (%s)' % (k, v))
    if SIGHT['EDGE_X'] + SIGHT['STEP'] / 2 + 24 > 720: prob.append('SIGHT.EDGE_X %s puts the edge arrows (24 px art) off a 4:3 screen (1440 wide: half 720)' % SIGHT['EDGE_X'])
    return prob


# ================================================================ R2 word limits on the script's own strings (overhaul 4)
# docs/OVERHAUL_4.md R2: a toast at most 5 words (7 for a first-time hint), a prompt a key and at most 3 words, a hold bar 2, an
# announcement title 3 and subtitle 8. The script's calls are read from src/*.js: the argument's string literals are counted as words,
# every other operand (a name, a number, a call) as one word, and a ternary by its longest branch. Lines may opt out with "// words-ok".
WORD_CALLS = {'toast': [(1, 5)], 'toastSlot': [(1, 5)], 'toastTeam': [(1, 5)], 'drawHold': [(1, 2)], 'hintOnce': [(2, 7)],
              'uiAnnounce': [(1, 3), (2, 8)], 'announceTeam': [(1, 3), (2, 8)]}
KEY_TOKENS = {'E', 'F', 'R', 'G', 'MOUSE1', 'MOUSE2', 'SPACE', 'SHIFT', 'CTRL'}
# (overhaul 4 fix pass) the calls above count a leading key as a word (a toast's key is part of its text); the prompt builders' returns
# are scanned too, their leading key not counted (R2: a key and at most 3 words; a status line 4 words and its numbers). Seat texts:
# seatHint is an instrument line (5), seatToast a first-time hint (7).
WORD_CALLS.update({'uiClass': [(1, 3)]})
PROMPT_FUNCS = {'flagPrompt': 4, 'tickBattery': 3, 'tickArmory': 4, 'tickObserver': 2, 'seatHint': 5, 'seatToast': 7}


def _js_args(src, i):
    """the top-level arguments of the call whose '(' is at src[i]: [(text, offset)]"""
    out, depth, q, start, j = [], 0, '', i + 1, i
    while j < len(src):
        c = src[j]
        if q:
            if c == '\\': j += 2; continue
            if c == q: q = ''
        elif c in '"\'`': q = c
        elif c in '([{': depth += 1
        elif c in ')]}':
            depth -= 1
            if depth == 0: out.append((src[start:j], start)); return out
        elif c == ',' and depth == 1: out.append((src[start:j], start)); start = j + 1
        j += 1
    return out


def _split_top(expr, seps):
    parts, depth, q, cur, j = [], 0, '', '', 0
    while j < len(expr):
        c = expr[j]
        if q:
            cur += c
            if c == '\\' and j + 1 < len(expr): cur += expr[j + 1]; j += 2; continue
            if c == q: q = ''
        elif c in '"\'`': q = c; cur += c
        elif c in '([{': depth += 1; cur += c
        elif c in ')]}': depth -= 1; cur += c
        elif depth == 0 and c in seps: parts.append(cur); cur = ''
        else: cur += c
        j += 1
    parts.append(cur)
    return parts


def _expr_words(expr, drop_key=False):
    """(words, text) of the longest branch of a string expression; drop_key: a leading key token is not a word (prompts)"""
    best = (0, '')
    branches = _split_top(expr, '?:')
    if len(branches) > 1: branches = branches[1:]             # the condition is not shown
    for br in branches:
        n, txt = 0, []
        for op in _split_top(br, '+'):
            op = op.strip()
            if not op: continue
            m = re.fullmatch(r'(["\'])(.*)\1', op, re.S)
            if m:
                ws = re.findall(r"[A-Za-z0-9!%][A-Za-z0-9!%'./-]*", m.group(2))
                if drop_key and not txt and ws and ws[0] in KEY_TOKENS: ws = ws[1:]      # the key token of a prompt is not a word
                n += len(ws); txt.append(m.group(2))
            elif re.fullmatch(r'\(.*\)', op, re.S) and ('?' in op): n += 1; txt.append('<..>')
            else: n += 1; txt.append('<' + op[:18] + '>')
        if n > best[0]: best = (n, ''.join(txt))
    return best


def script_words(src_dir=None):
    """R2 problems in src/*.js: (file, line, call, words, limit, text)"""
    src_dir = src_dir or os.path.join(HERE, '..', 'src')
    out = []
    for fn in sorted(os.listdir(src_dir)):
        if not re.match(r'^\d\d_.*\.js$', fn): continue
        src = open(os.path.join(src_dir, fn), encoding='utf-8').read()
        for m in re.finditer(r'(?<![\w.])(%s)\s*\(' % '|'.join(WORD_CALLS), src):
            if src[max(0, m.start() - 9):m.start()].endswith('function '): continue
            line_no = src.count('\n', 0, m.start()) + 1
            line = src.split('\n')[line_no - 1]
            if 'words-ok' in line: continue
            args = _js_args(src, m.end() - 1)
            for idx, lim in WORD_CALLS[m.group(1)]:
                if idx >= len(args): continue
                n, txt = _expr_words(args[idx][0])
                if n > lim: out.append((fn, line_no, m.group(1), n, lim, txt))
        # the prompt builders' return values (fix pass); `prompt = <expr>` elsewhere is left to the states' _max_words
        for m in re.finditer(r'function (%s)\s*\(' % '|'.join(PROMPT_FUNCS), src):
            b0 = src.index('{', m.end()); depth = 0; j = b0
            while j < len(src):
                if src[j] == '{': depth += 1
                elif src[j] == '}':
                    depth -= 1
                    if depth == 0: break
                j += 1
            body = src[b0:j]
            for r in re.finditer(r'\breturn\s+([^;]+);', body):
                expr = r.group(1).strip()
                if not re.search(r'["\']', expr): continue
                line_no = src.count('\n', 0, b0 + r.start()) + 1
                if 'words-ok' in src.split('\n')[line_no - 1]: continue
                n, txt = _expr_words(expr, drop_key=True)
                lim = PROMPT_FUNCS[m.group(1)]
                if n > lim: out.append((fn, line_no, m.group(1), n, lim, txt))
    return out


# ================================================================ states for hud_check.py (and docs/HUD.md)
def states():
    S = SIGHT
    gx = lambda px_: 'x%d' % (int(round(px_ / float(S['STEP']))) + S['NX'])
    gy = lambda py_: 'y%d' % (int(round(py_ / float(S['STEP']))) + S['NY'])
    obj = {'mv_obj': {'add': ['show', 'me_ct']}, 'mv_tk_t': {'text': '312'}, 'mv_tk_ct': {'text': '287', 'add': ['bleed']},
           'mv_phase': {'text': 'BATTLE', 'add': ['ph_battle']}, 'mv_clock': {'text': '14:32'},
           'mv_tkbar_t': {'add': ['w16']}, 'mv_tkbar_ct': {'add': ['w14']},
           'mv_flag_a': {'add': ['own_t', 'cap0']}, 'mv_flag_b': {'add': ['own_n', 'cap6', 'capt_ct']}, 'mv_flag_c': {'add': ['own_t', 'cap0']},
           'mv_flag_d': {'add': ['own_ct', 'cap3', 'capt_t', 'contest']}, 'mv_flag_e': {'add': ['own_ct', 'cap0']},
           'mv_fst_b': {'text': 'CAPTURING', 'add': ['fs_ct']}, 'mv_fst_d': {'text': 'CONTESTED', 'add': ['fs_warn']},
           'mv_fst_e': {'text': 'BLOCKED 1/2', 'add': ['fs_warn']}}
    pilot = dict(obj, **{
        'mv_fly': {'add': ['show', 'seat_pilot']}, 'mv_hdg': {'add': ['h9']}, 'mv_hdg_txt': {'text': '045'},
        'mv_hm_roll': {'add': ['x72']}, 'mv_hm_bank': {'add': ['x77']}, 'mv_hm_pitch': {'add': ['y41']}, 'mv_hm_ias': {'text': '118'}, 'mv_hm_alt': {'text': '42'},
        'mv_hm_vs': {'text': '+2.4 M/S'}, 'mv_hm_vsi': {'add': ['p12']}, 'mv_hm_tq': {'add': ['w14']}, 'mv_hm_tq_txt': {'text': '86'},
        'mv_hm_nr': {'add': ['w17']}, 'mv_hm_nr_txt': {'text': '99'}, 'mv_hm_coll': {'add': ['w11']}, 'mv_hm_slip': {'add': ['p12']},
        'mv_hm_hold': {}, 'mv_hm_view': {'add': ['v_cockpit']}, 'mv_hm_hp': {'add': ['hp14']}, 'mv_hm_wpn': {'text': 'RKT 4   GUN 400   MSL 4'},
        'mv_hm_warn1': {'add': ['on'], 'text': 'LOW RPM'}, 'mv_hm_warn2': {'add': ['on'], 'text': 'PULL UP'},
        'mv_seat_1': {'text': 'PILOT    skink52', 'add': ['me']}, 'mv_seat_2': {'text': 'GUNNER   Bot Wesley'}, 'mv_seat_3': {'text': 'WING L   -'},
        'mv_seat_4': {'text': 'WING R   Maru'}, 'mv_fly_info': {'text': 'HOVER HOLD'},
        'mv_xhair': {'add': ['xh_show']},
        'mv_pgun': {'add': ['on', gx(24)]}, 'mv_pguny': {'add': [gy(60)]},
        'mv_prkt': {'add': ['on', gx(-12)]}, 'mv_prkty': {'add': [gy(132)]},
        'mv_pfpm': {'add': ['on', gx(36)]}, 'mv_pfpmy': {'add': [gy(24)]},
        'mv_pbore': {'add': ['on', gx(0)]}, 'mv_pborey': {'add': [gy(-48)]}})
    pilot2 = dict(pilot, **{'mv_hm_roll': {'add': ['x83']}, 'mv_hm_bank': {'add': ['x61']}, 'mv_hm_pitch': {'add': ['y28']}, 'mv_hm_hold': {'add': ['on']}, 'mv_hm_view': {'add': ['v_chase']},
                            'mv_hm_warn1': {'add': ['on'], 'text': 'VRS'}, 'mv_hm_warn2': {'add': ['on'], 'text': 'OVERTORQUE'},
                            'mv_hm_warn3': {'add': ['on'], 'text': 'RTB'}, 'mv_hm_tq': {'add': ['w20']}, 'mv_hm_tq_txt': {'text': '112'},
                            'mv_pgun': {'add': ['on', gx(S['EDGE_X'])]}, 'mv_pguny': {'add': [gy(-120)]}, 'mv_pguna': {'add': ['edge', 'd7']},
                            'mv_hm_ias': {'text': '12'}, 'mv_hm_alt': {'text': '6'}, 'mv_hm_vs': {'text': '-4.8 M/S'}, 'mv_hm_vsi': {'add': ['p5']}})
    return {
        'lobby': {'_chat_top': 800,
                  'mv_obj': {'add': ['show', 'me_t']}, 'mv_tk_t': {'text': '400'}, 'mv_tk_ct': {'text': '400'}, 'mv_tkbar_t': {'add': ['w20']}, 'mv_tkbar_ct': {'add': ['w20']},
                  'mv_phase': {'text': 'PREPARE', 'add': ['ph_prep']}, 'mv_clock': {'text': '0:12'},
                  'mv_flag_a': {'add': ['own_t']}, 'mv_flag_b': {'add': ['own_n']}, 'mv_flag_c': {'add': ['own_n']}, 'mv_flag_d': {'add': ['own_n']}, 'mv_flag_e': {'add': ['own_ct']},
                  'mv_fst_b': {'text': 'NEED 2'}, 'mv_fst_d': {'text': 'NEED 2'},
                  'mv_brief': {'add': ['show']}, 'mv_brief_role': {'text': 'SUPPORT MG'}, 'mv_brief_l1': {'text': 'MOSIN PU'},
                  'mv_brief_l2': {'text': 'MOUSE1 / MOUSE2  CLASS'},
                  'mv_brief_spawn': {'text': 'DEPLOY  E CRASH SITE   R'}, 'mv_brief_count': {'text': 'ASSAULT IN 12'},
                  'mv_feed_1': {'add': ['show'], 'text': 'We are down to 50 tickets'}},
        # overhaul 4 (playtest of mv-1.0.1: "the ROUND 1 HUD overlays the role information"): the round's first seconds in the briefing
        # room, every panel that can show at once; nothing may overlap at 4:3, 16:10, 16:9 or 21:9 (hud_check "_no_overlap")
        'round_start': {'_extends': 'lobby', '_chat_top': 600,
                        'mv_announce': {'add': ['show', 'an_neutral', 'bd_n', 'pop1']}, 'mv_an_title': {'text': 'ROUND 1'}, 'mv_an_sub': {'text': 'PAVN 0  :  US 0'},
                        'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'SNIPER: ALL ISSUED'},
                        'mv_cls': {'add': ['show', 'hl1']}, 'mv_cls_title': {'text': 'CLASS: PILOT'},
                        'mv_cls_l1': {'text': 'FIVE-SEVEN  +  MEDI-SHOT'}, 'mv_cls_l2': {'text': 'E AT A HELICOPTER: FLY'},
                        'mv_cls_foot': {'text': '!class <name>   (in the briefing: MOUSE1 / MOUSE2)'},
                        'mv_help': {'add': ['show']}, 'mv_help_title': {'text': 'COMMANDS  1/3'}, 'mv_help_l1': {'text': '!spawn a-e | base | heli'},
                        '_no_overlap': [['mv_announce', 'mv_brief'], ['mv_announce', 'mv_toast'], ['mv_brief', 'mv_toast'], ['mv_brief', 'mv_cls'],
                                        ['mv_brief', 'mv_help'], ['mv_brief', 'mv_info'], ['mv_announce', 'mv_help'], ['mv_toast', 'mv_cls'],
                                        ['mv_announce', 'mv_status'], ['mv_brief', 'mv_obj'], ['mv_announce', 'mv_obj'], ['mv_brief', 'mv_feed_1']],
                        '_max_words': {'mv_an_title': 3, 'mv_an_sub': 8, 'mv_toast_text': 5, 'mv_brief_role': 3, 'mv_brief_l2': 4}},
        'deploy': dict(obj, **{
            'mv_announce': {'add': ['show', 'an_neutral', 'bd_ct', 'pop2']}, 'mv_an_title': {'text': 'ASSAULT BEGINS'}, 'mv_an_sub': {'text': 'HOLD 3 FLAGS: PAVN BLEEDS'},
            'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'SUPPORT MG  M60  + FRAGS'},
            'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'F  ARMORY'},
            'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'REPAIRING'}, 'mv_hold_bar': {'add': ['p8']},
            'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'FLAG CRATES REFILL YOUR MEDI-SHOT'},
            'mv_feed_1': {'add': ['show', 'feed_good'], 'text': 'We took B BRIDGE'},
            '_no_overlap': [['mv_announce', 'mv_status'], ['mv_announce', 'mv_hold'], ['mv_announce', 'mv_prompt'], ['mv_announce', 'mv_toast'],
                            ['mv_hold', 'mv_prompt'], ['mv_prompt', 'mv_toast'], ['mv_status', 'mv_feed_1'], ['mv_announce', 'mv_obj']],
            '_max_words': {'mv_an_title': 3, 'mv_an_sub': 8, 'mv_toast_text': 7, 'mv_prompt_text': 4, 'mv_hold_text': 2, 'mv_st_role': 5}}),
        'infantry': dict(obj, **{
            'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'INFANTRY  AK-47  12 PTS'},
            'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'FIRE MISSION'}, 'mv_hold_bar': {'add': ['p13']},
            'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  GUNNER'},
            'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'HOLD E ON GROUND: CALL ARTILLERY'},
            '_max_words': {'mv_prompt_text': 4, 'mv_hold_text': 2, 'mv_toast_text': 7, 'mv_st_role': 5},
            'mv_feed_1': {'add': ['show', 'feed_good'], 'text': 'We took B BRIDGE'},
            'mv_feed_2': {'add': ['show', 'feed_bad'], 'text': 'Our howitzer 2 is knocked out'},
            'mv_feed_3': {'add': ['show'], 'text': 'p12 shot down a UH-1 over C VILLAGE'}}),
        'capture': dict(obj, **{'mv_flag_c': {'add': ['own_t', 'cap6', 'capt_ct', 'here']}, 'mv_fst_c': {'text': 'CAPTURING', 'add': ['fs_ct']},
                                'mv_announce': {'add': ['show', 'an_good', 'bd_ct', 'ltr_b', 'pop1']}, 'mv_an_title': {'text': 'CRASH SITE CAPTURED'},
                                'mv_an_sub': {'text': 'US 3  :  PAVN 2 FLAGS'},
                                'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'INFANTRY  FAMAS  16 PTS'},
                                'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'UPGRADE READY  F AT RACK'}}),
        'contested': dict(obj, **{'mv_flag_b': {'add': ['own_t', 'cap4', 'capt_ct', 'here', 'contest']}, 'mv_fst_b': {'text': 'CONTESTED', 'add': ['fs_warn']},
                                  'mv_announce': {'add': ['show', 'an_warn', 'bd_n', 'pop2']}, 'mv_an_title': {'text': 'LAST 50 TICKETS'},
                                  'mv_an_sub': {'text': 'TAKE FLAGS BACK'}}),
        # (overhaul 6 integration, C16) page 2 of src/90_main.js HELP_PAGES as the game writes it (the four S3 classes, the S2 armory)
        'help': dict(obj, **{'mv_help': {'add': ['show']}, 'mv_help_title': {'text': 'COMMANDS 2/3'},
                             'mv_help_l1': {'text': '!armory: AK M4 AWP PILOT'}, 'mv_help_l2': {'text': '!rifle !mg !sniper: KIT'},
                             'mv_help_l3': {'text': 'SUPPORT: F OR !crate: AMMO'}, 'mv_help_l4': {'text': 'PILOT: HOLD E: STEAL A HELI'},
                             'mv_help_l5': {'text': 'HOLD E ON GROUND: ARTILLERY'}, 'mv_help_foot': {'text': '!help 3 for more   (2/3)'},
                             'mv_xhair': {'add': ['xh_show']}}),
        'fly_pilot': pilot,
        'fly_pilot_2': pilot2,
        # overhaul 2: the class popup, the aid indicator both ways, the missile seeker and lock (on screen and as an edge arrow).
        # (overhaul 6 integration, C16) the class menu as S3's src/20_players.js classLine writes it: the four classes (INFANTRY,
        # SNIPER, SUPPORT, PILOT), one line each, weapon + ability + count / limit or the PILOT's price; lines 5-6 stay empty. The
        # longest real lines: the US PILOT's ("NO HELI" is 7 characters like "12 PTS" + 1) and the SNIPER's with the AWP.
        'class_list': dict(obj, **{
            'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'SUPPORT  M60  9 PTS'},
            'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': '+ MEDI-SHOT'},
            'mv_cls': {'add': ['show', 'hl3']}, 'mv_cls_title': {'text': 'SUPPORT IS FULL (4)'},
            'mv_cls_l1': {'text': '   INFANTRY  M4A1-S  TAKES AND HOLDS FLAGS'}, 'mv_cls_l2': {'text': '   SNIPER  AWP  SCOPE, LONG RANGE  5/5'},
            'mv_cls_l3': {'text': '> SUPPORT  M60  F: AMMO CRATE  4/4'}, 'mv_cls_l4': {'text': '   PILOT  FIVE-SEVEN  E: FLY, HOLD E: STEAL ONE  NO HELI'},
            'mv_cls_l5': {'text': ''}, 'mv_cls_l6': {'text': ''},
            'mv_cls_foot': {'text': 'MOUSE1 / MOUSE2  CHANGE      !class <name>'}}),
        'class_card': dict(obj, **{
            'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'SNIPER  SSG 08  8 PTS'},
            'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'MEDI-SHOT 42 S'},
            'mv_cls': {'add': ['show', 'hl2']}, 'mv_cls_title': {'text': 'CLASS: SNIPER'},
            'mv_cls_l1': {'text': '   INFANTRY  GALIL AR  TAKES AND HOLDS FLAGS'}, 'mv_cls_l2': {'text': '> SNIPER  SSG 08  SCOPE, LONG RANGE  3/5'},
            'mv_cls_l3': {'text': '   SUPPORT  RPD  F: AMMO CRATE  2/4'}, 'mv_cls_l4': {'text': '   PILOT  TEC-9  E: FLY, HOLD E: STEAL ONE  12 PTS'},
            'mv_cls_l5': {'text': ''}, 'mv_cls_l6': {'text': ''},
            'mv_cls_foot': {'text': '!class <name>: AT YOUR NEXT DEPLOY'}}),
        'fly_missile': dict(pilot, **{'mv_msl': {'add': ['show', 'ms_seek']}, 'mv_msl_txt': {'text': 'MSL  SEEKING'},
                                      'mv_pmsl': {'add': ['on', gx(-84)]}, 'mv_pmsly': {'add': [gy(-36)]}, 'mv_pmsla': {'add': ['ms_seek']},
                                      'mv_hm_wpn': {'text': 'BRG 16   GUN 400   MSL 2'}}),
        'fly_missile_lock': dict(pilot, **{'mv_msl': {'add': ['show', 'ms_lock']}, 'mv_msl_txt': {'text': 'LOCK  -  FIRE'},
                                           'mv_pmsl': {'add': ['on', gx(120)]}, 'mv_pmsly': {'add': [gy(-96)]}, 'mv_pmsla': {'add': ['ms_lock']},
                                           'mv_prkt': {'add': ['on', gx(-S['EDGE_X'])]}, 'mv_prkty': {'add': [gy(-24)]}, 'mv_prkta': {'add': ['edge', 'd4']},
                                           'mv_hm_wpn': {'text': 'MSL 1   GUN 320'}}),
        'fly_missile_edge': dict(pilot2, **{'mv_msl': {'add': ['show', 'ms_lock']}, 'mv_msl_txt': {'text': 'LOCK  -  FIRE'},
                                            'mv_pmsl': {'add': ['on', gx(S['EDGE_X'])]}, 'mv_pmsly': {'add': [gy(120)]}, 'mv_pmsla': {'add': ['ms_lock', 'edge', 'd1']}}),
        'fly_gunner': dict(obj, **{
            'mv_fly': {'add': ['show', 'seat_gunner']}, 'mv_ai_roll': {'add': ['x34']}, 'mv_ai_pitch': {'add': ['pit12']}, 'mv_n_alt': {'add': ['a9']},
            'mv_hdg': {'add': ['h40']}, 'mv_hdg_txt': {'text': '200'}, 'mv_alt_txt': {'text': '45'}, 'mv_heli_hp': {'add': ['hp17']},
            'mv_seat_1': {'text': 'PILOT    Bot Kyle'}, 'mv_seat_2': {'text': 'GUNNER   skink52', 'add': ['me']}, 'mv_seat_3': {'text': 'RIDER    -'},
            'mv_gun': {'add': ['show']}, 'mv_gun_name': {'text': 'PK DOOR GUN'}, 'mv_gun_ammo': {'text': 'BELT 87'}, 'mv_gun_heat': {'add': ['ht6']},
            'mv_xhair': {'add': ['xh_show']}, 'mv_pgun': {'add': ['on', gx(-30)]}, 'mv_pguny': {'add': [gy(18)]},
            'mv_feed_1': {'add': ['show', 'feed_bad'], 'text': 'C VILLAGE is under attack'}}),
        'mounted_hot': dict(obj, **{'mv_gun': {'add': ['show', 'hot']}, 'mv_gun_name': {'text': 'M2 .50 CAL'}, 'mv_gun_ammo': {'text': 'RELOADING 3 s'},
                                    'mv_gun_heat': {'add': ['ht10']}, 'mv_xhair': {'add': ['xh_hot']},
                                    'mv_pgun': {'add': ['on', gx(12)], }, 'mv_pguny': {'add': [gy(24)]}, 'mv_pguna': {'add': ['far']},
                                    'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': '[E]  Leave the gun'}}),
        'mounted_limit': dict(obj, **{'mv_gun': {'add': ['show']}, 'mv_gun_name': {'text': 'DSHK 12.7'}, 'mv_gun_ammo': {'text': 'BELT 50'},
                                      'mv_gun_heat': {'add': ['ht3']}, 'mv_xhair': {'add': ['xh_limit']},
                                      'mv_pgun': {'add': ['on', gx(0)]}, 'mv_pguny': {'add': [gy(-6)]}}),
        'board': dict(obj, **{
            '_chat_top': 800, 'mv_tk_ct': {'text': '287'},
            'mv_board': {'add': ['show', 'lay_laid']}, 'mv_ret': {'add': ['on', 'x74']}, 'mv_rety': {'add': ['y52']},
            'mv_lock': {'add': ['on', 'x76']}, 'mv_locky': {'add': ['y50']}, 'mv_cep': {'add': ['on', 'cep4']},
            'mv_gpos': {'add': ['on', 'x121']}, 'mv_gposy': {'add': ['y116']},
            'mv_imp0': {'add': ['on', 'x78']}, 'mv_imp0y': {'add': ['y47']}, 'mv_imp1': {'add': ['on', 'x70']}, 'mv_imp1y': {'add': ['y55']},
            'mv_imp2': {'add': ['on', 'x82']}, 'mv_imp2y': {'add': ['y58']},
            'mv_msn0': {'add': ['on', 'sel', 'x76']}, 'mv_msn0y': {'add': ['y50']}, 'mv_msn1': {'add': ['on', 'x47']}, 'mv_msn1y': {'add': ['y90']},
            'mv_msn2': {'add': ['on', 'x112']}, 'mv_msn2y': {'add': ['y68']},
            'mv_fl0': {'add': ['on', 'x34']}, 'mv_fl0y': {'add': ['y38']}, 'mv_fl1': {'add': ['on', 'x30']}, 'mv_fl1y': {'add': ['y47']},
            'mv_b_range': {'text': '2240 M'}, 'mv_b_grid': {'text': ''}, 'mv_b_gun': {'text': 'GUN 2  LOADING 3'},
            'mv_b_shell': {'text': 'SMOKE'}, 'mv_b_state': {'text': 'WASD AIM  R MARK  MOUSE1 FIRE  E OFF'},
            'mv_b_msn': {'text': 'MISSION 1/3'}, 'mv_b_stats': {'text': ''},
            '_max_words': {'mv_b_gun': 4, 'mv_b_shell': 2, 'mv_b_range': 2, 'mv_b_msn': 2}}),
        'end': dict(obj, **{
            '_chat_top': 800, 'mv_phase': {'text': 'ROUND OVER', 'add': ['ph_end']}, 'mv_clock': {'text': '0:09'},
            'mv_end': {'add': ['show', 'win_ct', 'res_win']}, 'mv_end_title': {'text': 'VICTORY'}, 'mv_end_sub': {'text': 'US FORCES HOLD THE VALLEY'},
            'mv_end_tk_t': {'text': '0'}, 'mv_end_fl_t': {'text': '1'}, 'mv_end_tk_ct': {'text': '212'}, 'mv_end_fl_ct': {'text': '4'},
            'mv_end_n1': {'text': '1.  skink52', 'add': ['tm_ct']}, 'mv_end_k1': {'text': '24'}, 'mv_end_c1': {'text': '5'},
            'mv_end_n2': {'text': '2.  Maru', 'add': ['tm_t']}, 'mv_end_k2': {'text': '19'}, 'mv_end_c2': {'text': '2'},
            'mv_end_n3': {'text': '3.  Bot Wesley', 'add': ['tm_ct']}, 'mv_end_k3': {'text': '15'}, 'mv_end_c3': {'text': '3'},
            'mv_end_foot': {'text': 'NEXT ROUND IN 9'}}),
    }


def fly_preview(D, path, roll=15, pitch=-6, spd=68, alt=132, vsi=3, hdg=45, hp=6, pilot=True):
    """the instrument cluster drawn the way Panorama will (needle and horizon rotations, the class-picked frames): hud_check.py
    does not rotate, so this is the picture to judge the gauges by. pitch in degrees, nose up positive (pit = 10 + pitch / 2)."""
    L = lambda n: Image.open(os.path.join(D, n + '.png')).convert('RGBA')
    k = 2; W, H = 716 * k, 310 * k
    yy = np.linspace(0, 1, H)[:, None, None]
    bg = np.array([120, 150, 150]) * (1 - yy) + np.array([52, 70, 40]) * yy
    im = Image.fromarray(np.dstack([np.repeat(bg, W, 1), np.full((H, W), 255)]).astype(np.uint8), 'RGBA')
    oy = 110 * k
    im.alpha_composite(L('dash'), (0, oy))
    im.alpha_composite(L('hp_%d' % max(0, min(20, hp))), (HPX * k, oy + 16 * k))
    if hp < 10: im.alpha_composite(L('rtb_on'), (RTBX * k, oy + 10 * k))

    def put(layer, i): im.alpha_composite(layer.resize((G * k, G * k), Image.LANCZOS), (GX[i] * k, oy + GY * k))
    if pilot:
        put(L('g_asi'), 0); put(L('g_needle').rotate(-spd * 3.0, resample=Image.BICUBIC), 0); put(L('g_bezel'), 0)
        put(L('g_vsi'), 3); put(L('g_needle_vsi').rotate(-vsi * 13.5, resample=Image.BICUBIC), 3); put(L('g_bezel'), 3)
    else:
        put(L('g_blank'), 0); put(L('g_blank'), 3)
    put(L('g_alt'), 2); put(L('g_needle').rotate(-(alt % 100) * 3.6, resample=Image.BICUBIC), 2); put(L('g_bezel'), 2)
    pit = max(0, min(20, int(round(10 + pitch / 2.0))))
    ball = L('ai_%d' % pit).resize((G * k, G * k), Image.LANCZOS)
    ball.alpha_composite(L('ai_ptr').resize((G * k, G * k), Image.LANCZOS))
    put(ball.rotate(-roll, resample=Image.BICUBIC), 1); put(L('g_bezel_ai'), 1)
    tx = (716 - TAPE_WIN - 24) // 2
    im.alpha_composite(L('tape_%d' % (int(round(hdg / 5.0)) % 72)), ((tx + 12) * k, 12 * k)); im.alpha_composite(L('tape_frame'), (tx * k, 0))
    d = ImageDraw.Draw(im)
    d.text(((tx + 12 + TAPE_WIN / 2) * k, (TAPE_H + 41) * k), '%03d' % hdg, font=font(19 * k), fill=AMBER + (255,), anchor='mm')
    f = font(17 * k)
    if pilot:
        d.text(((GX[0] + G / 2) * k, oy + (GY + G / 2 - 24) * k), str(spd), font=f, fill=PHOS + (255,), anchor='mm')
        d.text(((RKX + 70) * k, oy + 23 * k), 'RKT 22', font=f, fill=PHOS + (255,), anchor='mm')
    d.text(((GX[2] + G / 2) * k, oy + (GY + G / 2 - 24) * k), str(alt), font=f, fill=PHOS + (255,), anchor='mm')
    im.convert('RGB').save(path)


def hmd_preview(D, path, roll=12.0, pitch=-4.0, ias=118, alt=42, vs=2.4, tq=0.86, nr=0.99, coll=0.55, slip=2.0, warn=('LOW RPM',),
                hold=False, view='cockpit', hp=14, pips=None, wpn='RKT 22   GUN 400'):
    ladder_roll = 0.0 if view == 'cockpit' else roll       # the cockpit view does not roll: the ladder stays level with the world
    """the pilot's helmet sight drawn the way Panorama will (ladder rolled and pitched, frames picked by class) over a stand-in
    valley view whose horizon matches the ladder: hud_check.py does not rotate, so this is the picture to judge the sight by.
    roll / pitch in Source degrees (pitch + = nose down). pips: {kind: (dx, dy)} px from the screen centre."""
    L = lambda n: Image.open(os.path.join(D, n + '.png')).convert('RGBA')
    W, H = 1920, 1080; cx, cy = W / 2.0, H / 2.0; ox = (W - HMD_W) // 2
    n_roll = max(0, min(HMD_ROLL_STEPS - 1, int(round(-ladder_roll / (360.0 / HMD_ROLL_STEPS))) + HMD_ROLL_STEPS // 2))
    th = math.radians((n_roll - HMD_ROLL_STEPS // 2) * 360.0 / HMD_ROLL_STEPS)
    n_p = max(0, min(2 * HMD_PITCH, int(round(-pitch)) + HMD_PITCH)); t = (n_p - HMD_PITCH) * HMD_PPD
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    s = (xx - cx + t * math.sin(th)) * -math.sin(th) + (yy - cy - t * math.cos(th)) * math.cos(th)
    sky = np.clip(-s / 500.0, 0, 1)[..., None]; gnd = np.clip(s / 700.0, 0, 1)[..., None]
    rgb = np.where((s < 0)[..., None], np.array([196, 214, 214]) * (1 - sky) + np.array([92, 132, 170]) * sky,
                   np.array([96, 112, 60]) * (1 - gnd) + np.array([34, 52, 24]) * gnd)
    rgb += noise_img(W, H, 77, 3.0, 26.0)[..., None] * (s > 0)[..., None]
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.full((H, W), 255)]).astype(np.uint8), 'RGBA')

    def at(name, x, y, w, h_):
        im.alpha_composite(L(name).resize((int(w), int(h_)), Image.LANCZOS), (int(ox + x), int(y)))
    sq = Image.new('RGBA', (920, 920), (0, 0, 0, 0))
    lad = L('hm_ladder').resize((520, 920), Image.LANCZOS)
    sq.alpha_composite(lad, (200, 0)) if abs(t) < 1 else None
    if abs(t) >= 1:
        sh = Image.new('RGBA', (920, 920), (0, 0, 0, 0)); sh.paste(lad, (200, int(round(t)))); sq = sh
    sq = sq.rotate(-math.degrees(th), resample=Image.BICUBIC)
    im.alpha_composite(sq, (int(ox + HMD_W // 2 - 460), 80))
    C2 = HMD_W // 2
    at('hm_bank', C2 - HMD_BANK_R - 30, 540 - HMD_BANK_R - 30, 2 * HMD_BANK_R + 60, 150)
    nb = max(0, min(HMD_ROLL_STEPS - 1, int(round(roll / (360.0 / HMD_ROLL_STEPS))) + HMD_ROLL_STEPS // 2))
    bp = L('hm_bank_ptr').resize((2 * HMD_BANK_R, 2 * HMD_BANK_R), Image.LANCZOS).rotate(-(nb - HMD_ROLL_STEPS // 2) * 360.0 / HMD_ROLL_STEPS, resample=Image.BICUBIC)
    im.alpha_composite(bp, (int(ox + C2 - HMD_BANK_R), int(540 - HMD_BANK_R)))
    d = ImageDraw.Draw(im); f = lambda n: font(n)
    G_ = (128, 255, 150, 255)

    def txt(x, y, s_, size, anchor='mm', fill=G_):
        d.text((ox + x + 1.5, y + 1.5), s_, font=f(size), fill=(0, 0, 0, 200), anchor=anchor); d.text((ox + x, y), s_, font=f(size), fill=fill, anchor=anchor)
    at('hm_box_ias', C2 - 390, 500, 120, 66); txt(C2 - 330, 541, str(ias), 32)
    at('hm_box_alt', C2 + 270, 500, 120, 66); txt(C2 + 330, 541, str(alt), 32)
    txt(C2 + 388, 582, '%+.1f M/S' % vs, 17, 'rm')
    at('hm_vsi', C2 + 400, 420, 36, 240)
    nv = max(0, min(20, int(round(vs)) + 10)); at('hm_vsi_ptr', C2 + 400, 420 + 112 + (10 - nv) * 11, 36, 16)
    at('hm_gauges', C2 - 360, 600, 190, 180)
    for nm, v_, top, x in (('tq', tq, 1.3, 24), ('nr', nr, 1.15, 84), ('col', coll, 1.0, 144)):
        at('%s_%d' % (nm, max(0, min(20, int(round(v_ / top * 20))))), C2 - 360 + x, 622, 18, 130)
    txt(C2 - 360 + 33, 789, str(int(round(tq * 100))), 18); txt(C2 - 360 + 93, 789, str(int(round(nr * 100))), 18)
    for k, w_ in enumerate(warn[:3]):
        at('hm_warn', C2 - 240 + k * 163, 292, 154, 30); d.text((ox + C2 - 240 + k * 163 + 77, 307), w_, font=f(17), fill=(30, 6, 4, 255), anchor='mm')
    at('hm_slip', C2 - 85, 716, 170, 30); at('hm_ball', C2 - 85 + 74 + (max(0, min(20, int(round(slip)) + 10)) - 10) * 6, 720, 22, 22)
    at('hm_hold_on' if hold else 'hm_hold_off', C2 - 255, 716, 150, 30); at('hm_v_' + view, C2 + 105, 716, 150, 30)
    at('hm_hpframe', C2 - 250, 800, 580, 28); at('hp_%d' % hp, C2 - 250 + 96, 807, 220, 14); txt(C2 - 250 + 330, 815, wpn, 17, 'lm')
    tx = (W - TAPE_WIN - 24) // 2
    im.alpha_composite(L('tape_9').resize((TAPE_WIN, TAPE_H), Image.LANCZOS), (tx + 12, 190 + 12))
    im.alpha_composite(L('tape_frame').resize((TAPE_WIN + 24, 86), Image.LANCZOS), (tx, 190))
    d.text((tx + 12 + TAPE_WIN / 2, 190 + TAPE_H + 36), '045', font=f(21), fill=AMBER + (255,), anchor='mm')
    for k, (dx, dy) in (pips or {}).items():
        p_ = L('pip_' + k).resize((SB, SB), Image.LANCZOS); im.alpha_composite(p_, (int(cx + dx - SB / 2), int(cy + dy - SB / 2)))
    im.alpha_composite(L('xh_show').resize((72, 72), Image.LANCZOS), (int(cx - 36), int(cy - 36)))
    im.convert('RGB').save(path)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    out = args[0] if args else os.path.join(HERE, '..', 'out', 'addon')
    h, xp, cp = build(out, art='--no-art' not in argv)
    D = os.path.join(out, 'panorama/images/custom_game/mv')
    xml = open(xp, encoding='utf-8').read(); css = open(cp, encoding='utf-8').read()
    n_ids = len(re.findall(r'id="', xml))
    bad = []
    if n_ids > 400: bad.append('%d panel ids (budget 400, CS2 limit 1024)' % n_ids)
    for u in sorted(set(re.findall(r'custom_game/mv/([\w.]+)', css))):          # a css url with no picture kills the whole layout in CS2
        if not os.path.exists(os.path.join(D, u)): bad.append('css names a missing picture: ' + u + ('  (run render_board.py)' if u.startswith('board') else ''))
    for u in sorted(set(re.findall(r'\{images\}/(map_icons/[^"]+)', css))):
        if not os.path.exists(os.path.join(out, 'panorama/images', u)): bad.append('preload names a missing file (run render_board.py first): ' + u)
    prob, con = check_contract(xp, cp)
    bad += prob + cfg_problems()
    words = script_words()
    for (fn, ln, call, n, lim, txt) in words: print('WORDS: src/%s:%d %s: %d words, at most %d: %s' % (fn, ln, call, n, lim, txt))
    if words and '--words-strict' in argv: bad.append('%d HUD strings over the R2 word limits (docs/OVERHAUL_4.md R2)' % len(words))
    hp = write_hud_json(con, n_ids)
    pend = json.load(open(hp)).get('ids_pending') or []
    if pend: print('hud: NOTE %d overhaul-2 panel ids are built but held back from out/hud.json "ids" until docs/SCRIPT.md lists them '
                   '(copy the HUD-O2 table of docs/HUD.md into its HUD contract, then rerun): %s' % (len(pend), ' '.join(pend)))
    od = os.path.join(HERE, '..', 'out'); os.makedirs(os.path.join(od, 'hud'), exist_ok=True)
    sp = os.path.join(od, 'hud_states.json'); json.dump(states(), open(sp, 'w'), indent=1)
    fly_preview(D, os.path.join(od, 'hud', 'fly_preview_gunner.png'), roll=-10, pitch=4, alt=45, hdg=200, hp=17, pilot=False)
    for old in ('fly_preview.png', 'fly_preview_2.png'):                     # the pilot has the helmet sight now, not the dash
        if os.path.exists(os.path.join(od, 'hud', old)): os.remove(os.path.join(od, 'hud', old))
    hmd_preview(D, os.path.join(od, 'hud', 'hmd_preview.png'), pips={'gun': (24, 60), 'rkt': (-12, 132), 'fpm': (36, 24), 'bore': (0, -48)})
    hmd_preview(D, os.path.join(od, 'hud', 'hmd_preview_2.png'), roll=-28, pitch=7, ias=12, alt=6, vs=-4.8, tq=1.12, nr=0.88, coll=0.92, slip=-6,
                warn=('VRS', 'OVERTORQUE', 'LOW RPM'), hold=True, view='chase', hp=6, pips={'fpm': (-40, 160), 'bore': (0, -30)}, wpn='RE-ARM   GUN 120')
    print('hud: %d panel ids (contract: %s), %d pictures, %s' % (n_ids, len(con) if con else 'not found', len(os.listdir(D)), hp))
    for b in bad: print('HUD:', b)
    rc = 0
    if '--no-check' not in argv:
        rc = subprocess.call([sys.executable, '-I', os.path.join(HERE, 'hud_check.py'), '--addon', out, '--name', NAME, '--states', sp,
                              '--out', os.path.join(od, 'hud', 'hud'), '--text-fit'])
    sys.exit(1 if (bad or rc) else 0)


if __name__ == '__main__':
    main(sys.argv[1:])
