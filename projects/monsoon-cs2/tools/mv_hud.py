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
from warfare import hud_art

NAME = 'mg_monsoon'
IMG = 'file://{images}/custom_game/mv/'
# the WARFARE HUD face (docs/HUD.md "WARFARE identity"): narrow, open, one weight. Its capitals sit 0.23 em lower in the line than Stratum2's and
# the line is 1.45 em tall: lab() moves every label up and makes its box tall enough. Provisional until one look in CS2.
FONT = '"Noto Sans JP", "Noto Sans", Stratum2, Arial'
FONT_FILE = os.path.join(HERE, 'fonts', 'NotoSansJP-Bold-latin.ttf')      # what pictures and hud_check.py draw it with
FONT_UP, FONT_LINE = 0.23, 1.45
SHADOW = '0px 1px 2px 2.0 #000000' 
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
# WARFARE, Monsoon (design/warfare/BRAND.md): team colours never stand alone, a gain has an up mark, a loss a down mark, a warning stripes
KEY = (196, 186, 150); CREAM = (232, 221, 186); AMBER = (232, 162, 62); GREEN = CREAM; PHOS = (196, 238, 170); RED = (238, 92, 62)
TCOL = (226, 166, 62); CTCOL = (127, 178, 230); GREY = (180, 174, 144); FEED_GOOD = (186, 198, 132); FEED_BAD = (232, 104, 70)
# ---- box sizes used by both the art and the layout
# round 10 (skink52, 24 Dec: the bar opaque and at the very top, everything smaller, messages lower and narrower): the sizes below. On foot nothing
# of ours stands within CENTRE px of the crosshair but the sight itself (hud_check "_clear_centre")
CENTRE = 86                                                   # the green spread circle of a moving man, measured in the test pictures
INFO_W, GUN_W, GUN_H, GUN_Y = 320, 240, 76, 908
INFO_ROWS, INFO_LY, INFO_DY = 8, 44, 27                       # the info card (armory): up to 5 lines on the short plate, up to 8 on the tall one
INFO_H = {5: INFO_LY + 5 * INFO_DY + 36, 8: INFO_LY + 8 * INFO_DY + 36}
BRIEF_H, HELP_W, HELP_H = 105, 320, 200                     # briefing card; the !help / !controls popup (right column, as mv_info)
BRIEF_Y, BRIEF_W = 476, 560                                 # overhaul 4: under the centre band (announce 336-468), above y 600 (4:3 chat)
TAG_W, TAG_H = 160, 22                                      # the class tag: class and points, only while one of them is new (70_hud.js drawStatus)
ANN_W, ANN_H, ANN_Y = 460, 95, 350                          # announcement (captures, phases, last tickets): over the crosshair's circle (454), under the capture ring
# the message column under the crosshair's circle, top to bottom: hold bar, prompt, toast. A message's plate is as wide as its text needs: w0 / w1 / w2,
# set by 70_hud.js msgFit from the font's own widths (out/hud.json "adv")
HOLD_W, HOLD_H, HOLD_Y = 200, 30, 640
MSG_FONT, MSG_LS, MSG_PAD, TOAST_PAD = 17, 0.5, 13, 20
PROMPT_W, PROMPT_H, PROMPT_Y = (140, 226, 290), 30, 676
TOAST_W, TOAST_H, TOAST_Y = (200, 282, 392), 32, 712
END_W, END_H, END_Y = 700, 430, 216                         # win screen
FEED_W, FEED_H, FEED_Y, FEED_DY = 420, 23, 198, 25          # event feed: 3 lines under CS2's kill feed (which ends ~y 190)
# objective strip: at the very top of the screen and opaque (round 10), over CS2's round clock, its 0 : 0 and its count of the living, which ran beside
# our own clock (20:03 against 19:48). 564 wide: with ten men a side both ends fall into a gap between two of CS2's portraits (40 px each), so none is cut
# in half. Tickets either side, five 48 px badges in 74 px cells with name + state tag under them; the phase / clock tab under it covers the count of
# the living (y 76-90, with the bar's own foot); the capture ring of the flag he stands at under that
OBJ_W, OBJ_Y, OBJ_BAR, OBJ_CELL, OBJ_X0 = 564, 0, 83, 74, 97          # (25 Dec, skink52: "bar at top can be ~5 pixels bigger vertically") 78 -> 83, all under it 5 lower
OBJ_TK_W, OBJ_BADGE = 84, 48
OBJ_TAB_W, OBJ_TAB_Y, OBJ_TAB_H, OBJ_CAP_Y = 190, 81, 24, 111
OBJ_PAD = 2                                                  # the strip's content (54 + tag) moved down by this, so it stands in the middle of the 83 px
OBJ_CAP_W, OBJ_CAP_R = 128, 64                              # the capture ring's name plate and the ring
OBJ_H = OBJ_CAP_Y + OBJ_CAP_R + 24                          # 199: bar 0-83, tab 81-105, capture ring box 111-195
CS2_CLOCK = (42, 92)                                        # what the strip hides whole: W/2 +- 42, y 0-92 (measured in the test pictures: 920-1000, 4-90)
# shared sight grid (heli pilot, heli gunner, emplaced guns): one projector in 70_hud.js drawSight, one set of grid rules here.
# FOCAL px per unit of view tangent at 1080 high (CS2's 90 degrees across 4:3, as mg_trenchwarfare / IRONFRAME); STEP px a grid step;
# column classes x0..x(2NX-1) and row classes y0..y(2NY) REUSE the board's x / y class names (no new names: CS2 keeps a table of
# ~1024 class names per layout). Must match src/02_cfg_hud.js CONFIG.HUDCFG.SIGHT (checked in main()).
SIGHT = dict(FOCAL=720, STEP=12, NX=80, NY=45, EDGE_X=680, EDGE_Y=372)   # EDGE_X: inside a 4:3 screen (1440 x 1080: half 720), fix pass 16 Dec
SB = 96                                                     # every sight mark is a 96 px square, its art centred
HMD_PPD = SIGHT['FOCAL'] * math.pi / 180.0                  # pitch ladder px per degree (conformal at FOCAL)
HMD_W = 1000                                                # pilot symbology: a centred 1000 px column (fits 4:3: 220-1220 of 1440)
HUDG = (205, 240, 174)                                      # helmet sight labels
NEON = (128, 255, 150)                                      # what its pictures are drawn in: resight() turns it into the etched phosphor
# (26 Dec 2026, playtest 14) an entry (player, panel, class) is never freed (docs/HUD.md "Entries are never freed"), and a mark that moves over 160 + 91 steps left 251 of them for
# every man who ever flew. These marks are two panels, one in the other: the outer one jumps SPLIT steps at a time, the inner one does the rest: 14 + 12 classes instead of 160. Both
# move with the same linear transition, so the sum is the same movement. id -> (the fine panel's id, class letter, steps of the outer one); src/70_hud.js hStep does the same
SPLIT = 12
STEP2 = {**{'mv_p' + k: ('mv_p%sf' % k, 'x', SPLIT) for k in ('gun', 'rkt', 'fpm', 'bore', 'msl')}, **{'mv_p%sy' % k: ('mv_p%sz' % k, 'y', SPLIT) for k in ('gun', 'rkt', 'fpm', 'bore', 'msl')},
         **{i: (i + 'f', 'x', SPLIT) for i in ('mv_ret', 'mv_imp0', 'mv_imp1', 'mv_imp2')}, **{i + 'y': (i + 'z', 'y', SPLIT) for i in ('mv_ret', 'mv_imp0', 'mv_imp1', 'mv_imp2')},
         'mv_hm_roll': ('mv_hm_rollf', 'x', SPLIT), 'mv_hm_bank': ('mv_hm_bankf', 'x', SPLIT), 'mv_hm_pitch': ('mv_hm_pitchf', 'y', SPLIT)}
HMD_PITCH, HMD_ROLL_STEPS = 35, 144                          # ladder y0..y70 (+-35 degrees, 1 a step); roll x0..x143 = -180..+177.5 degrees, x72 level
HMD_BANK_R = 210                                             # bank scale radius about the screen centre (px at 1080 high)
BOARD_Y = 208
PIPS = ('gun', 'rkt', 'fpm', 'bore')
# overhaul 2 (16 Dec 2026, playtest feedback 6 / 7 / heli missiles):
# class popup: bottom centre, under the toast (680-732) and above CS2's money / health row (y 1000): 700 x 252 at y 740 (ends 992).
#   6 lines of CLS_CHARS at 20 px (overhaul 6 S3: 4 classes use 4; 6 kept so a longer list or a note still fits), a 24 px title, a footer. 700 wide: x 610-1310 at 1920, 370-1070 at
#   4:3 (there it crosses the chat box only while someone types, like the toast and the dash). classPopup cuts longer lines.
#   round 10: 540 x 218 at y 774, 16 px lines (the longest class line, INFANTRY's with its fire mission, is 50 characters = 427 px of 484)
CLS_W, CLS_H, CLS_Y, CLS_LINES, CLS_CHARS = 540, 218, 774, 6, 54
CLS_BUTTONS = 5                    # (PT9 1c) click targets over the class lines (CONFIG.GAME.CLASS_ORDER: up to 5 classes with the MEDIC)
CLS_LY, CLS_DY = 42, 25                                     # first line's top, line pitch
# missile seeker cue (missileState): the seeker / lock mark is a fifth sight mark 'msl' on the shared grid (an edge arrow off screen),
# and a tone box over the crosshair: MSL_Y (y 426-450: under the warning lamps 292-322, over the crosshair's circle)
MSL_Y, MSL_W, MSL_H = 426, 190, 24
# the aid station indicator (aidState): left column under the requisition row (480-530), above the chat (600)
SECOND_LABELS = ('AH-64', 'Mi-8TV', 'Mi-8')            # airframes that can come as a side's second helicopter: "SECOND AH-64 READY" (src: checked by cfg_problems)
FLAGS = [('a', 'PADDIES'), ('b', 'BRIDGE'), ('c', 'VILLAGE'), ('d', 'TEMPLE'), ('e', 'CRASH SITE')]
FB = [FONT_FILE, 'C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf']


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


def SIZES():
    """the sizes hud_art.py draws its plates for (display px)"""
    return dict(obj=(OBJ_W, OBJ_BAR, OBJ_TAB_W, OBJ_TAB_Y, OBJ_TAB_H, OBJ_TK_W, OBJ_X0, OBJ_CELL), pad=OBJ_PAD, prompt=(PROMPT_W, PROMPT_H), toast=(TOAST_W, TOAST_H),
                hold=(HOLD_W, HOLD_H), tag=(TAG_W, TAG_H), help=(HELP_W, HELP_H), cls=(CLS_W, CLS_H, CLS_LY, CLS_DY), gun=(GUN_W, GUN_H),
                dash=(DASH_W, DASH_H, GD, GX, GY, HPX, HPY, HPW, RTBX, RTBY))


ADV = {}


def text_px(text):
    """how wide a message stands on the screen (px at 1080), from the font's own widths"""
    if not ADV:
        f = ImageFont.truetype(FONT_FILE, 1000)
        for c in range(32, 127): ADV[chr(c)] = int(round(f.getlength(chr(c))))
    return sum(ADV.get(c, 1000) for c in text) * MSG_FONT / 1000.0 + MSG_LS * len(text)


def msg_step(text, prompt):
    """which plate (w0..w2) a message gets: the narrowest its text fits. 70_hud.js msgFit does the same sum with "adv" and "msg" of out/hud.json"""
    ws, pad = (PROMPT_W, MSG_PAD) if prompt else (TOAST_W, TOAST_PAD); t = text_px(text)
    return next((i for i, w in enumerate(ws) if t <= w - 2 * pad), 2)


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


# ---- geometry shared by the art and the layout
# the crew's dash (round 10): the two instruments they have, airframe and RTB lamp. The pilot has the helmet sight, so the dash's airspeed, vertical
# speed and rocket wells were never lit: gone
DASH_W, DASH_H, GD, GX, GY = 300, 156, 116, (28, 156), 34
HPX, HPY, HPW, RTBX, RTBY = 72, 11, 150, 234, 5
TZ = 0.8                                          # the heading tape's size on the screen
BW, BH = 900, 772                                 # board panel
MX, MY = 12, 52                                   # map inside the board panel
SX = MX + BOARD_PX + 12                           # side column x (224 wide)
FY = MY + BOARD_PX + 12                           # footer y
LAMPS = [('idle', 'STANDBY', (170, 174, 150), 0, 0), ('laying', 'LAYING', AMBER, 116, 0), ('laid', 'LAID', (120, 226, 140), 0, 40),
         ('disabled', 'DISABLED', RED, 116, 40)]


# ================================================================ pictures
def art_o2(D):
    """overhaul 2 pictures: the missile seeker / lock marks on the sight grid"""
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
    # (overhaul 4: the aid pill and its pictures are gone)


def art_overhaul(D):
    """overhaul 1 pictures: the shared sights, the pilot's helmet-sight symbology (resight() gives it its final colour and dark glass)"""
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
    p.circ(c, c, 8, outline=NEON + (255,), width=2.2)
    p.line([(c - 8, c), (c - 24, c)], NEON + (255,), 2.2); p.line([(c + 8, c), (c + 24, c)], NEON + (255,), 2.2); p.line([(c, c - 8), (c, c - 17)], NEON + (255,), 2.2)
    halo(p, 1.6, 150); p.glow(1.4, 0.5, NEON); p.save(D, 'pip_fpm')
    p = Art(SB, SB)                                           # boresight: the waterline "W"
    p.line([(c - 26, c), (c - 12, c), (c - 6, c + 8), (c, c), (c + 6, c + 8), (c + 12, c), (c + 26, c)], NEON + (255,), 2.2)
    halo(p, 1.6, 150); p.glow(1.4, 0.5, NEON); p.save(D, 'pip_bore')
    for nm, col in (('edge', CREAM), ('edge_rkt', AMBER)):    # off-screen arrow, pointing right (turned in 45 degree steps by the css)
        p = Art(SB, SB)
        for w, cc in ((5.0, dark), (2.4, col + (255,))): p.line([(c - 8, c - 18), (c + 14, c), (c - 8, c + 18)], cc, w)
        p.save(D, 'pip_' + nm)
    # ---------------- pilot helmet sight (green phosphor, dark halo, no picture of a cockpit)
    LW, LH = 520, 920; cx, cy = LW / 2.0, LH / 2.0
    L = Art(LW, LH)
    L.line([(76, cy), (cx - 64, cy)], NEON + (255,), 2.4); L.line([(cx + 64, cy), (LW - 76, cy)], NEON + (255,), 2.4)
    for deg in range(-35, 36, 5):
        if deg == 0: continue
        y = cy - deg * HMD_PPD
        if y < 6 or y > LH - 6: continue
        w0, w1 = 46, 126
        tick = 10 if deg > 0 else -10                         # end ticks point at the horizon
        for sx in (-1, 1):
            if deg > 0: L.line([(cx + sx * w0, y), (cx + sx * w1, y)], NEON + (255,), 2.0)
            else:
                for k in range(3):
                    a0 = w0 + k * 28; L.line([(cx + sx * a0, y), (cx + sx * (a0 + 18), y)], NEON + (255,), 2.0)
            L.line([(cx + sx * w0, y), (cx + sx * w0, y + tick)], NEON + (255,), 2.0)
            if deg % 10 == 0: L.text(cx + sx * (w1 + 22), y + 0.5, str(abs(deg)), 13, NEON + (255,), 'mm')
    halo(L, 1.8, 140); L.glow(1.2, 0.45, NEON); L.save(D, 'hm_ladder')
    # bank scale (fixed) and its pointer (turned by the bank about the screen centre): ticks at 0, 10, 20, 30, 45, 60 each way
    BR = HMD_BANK_R; bw_, bh_ = 2 * BR + 60, 150; bcx, bcy = bw_ / 2.0, BR + 30.0
    b = Art(bw_, bh_)
    for a_ in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60):
        r0 = BR; r1 = r0 - (16 if a_ % 30 == 0 or abs(a_) == 45 else 9)      # ticks inward: the arc's top stays under the warning lamps
        sa, ca = math.sin(math.radians(a_)), math.cos(math.radians(a_))
        b.line([(bcx + r0 * sa, bcy - r0 * ca), (bcx + r1 * sa, bcy - r1 * ca)], NEON + (255,), 2.2 if a_ % 30 == 0 else 1.6)
    b.arc(bcx, bcy, BR, -60, 60, NEON + (200,), 1.4)
    halo(b, 1.6, 130); b.glow(1.0, 0.4, NEON); b.save(D, 'hm_bank')
    b = Art(2 * BR, 2 * BR); b.poly([(BR, 22.0), (BR - 8, 37.0), (BR + 8, 37.0)], fill=NEON + (255,))
    halo(b, 1.4, 150); b.save(D, 'hm_bank_ptr')

    def box(w, h, cap, align='l'):
        b = Art(w, h + 16)
        b.text(4 if align == 'l' else w - 4, 7, cap, 10, NEON + (255,), 'lm' if align == 'l' else 'rm', 0.2)
        b.rect(1, 16, w - 1, h + 15, 3, outline=NEON + (255,), width=1.8)
        halo(b, 1.6, 120); b.glow(1.0, 0.4, NEON); return b
    box(120, 50, 'IAS  KM/H').save(D, 'hm_box_ias')
    box(120, 50, 'RALT  M', 'r').save(D, 'hm_box_alt')
    v = Art(36, 240)                                          # VSI scale: +-10 m/s, 11 px per step of 1 m/s
    v.line([(10, 10), (10, 230)], NEON + (255,), 1.8)
    for k in range(-10, 11):
        y = 120 - k * 11; v.line([(10, y), (10 + (12 if k % 5 == 0 else 6), y)], NEON + (255,), 1.8 if k % 5 == 0 else 1.2)
    v.text(30, 12, '+', 11, NEON + (255,), 'mm'); v.text(30, 228, '-', 13, NEON + (255,), 'mm')
    halo(v, 1.6, 120); v.glow(1.0, 0.4, NEON); v.save(D, 'hm_vsi')
    v = Art(36, 16); v.poly([(2, 8), (14, 1), (34, 1), (34, 15), (14, 15)], fill=NEON + (255,)); halo(v, 1.4, 140); v.save(D, 'hm_vsi_ptr')
    # engine gauges: TQ (0-130 %, red over 100), NR (0-115 %, green band 95-105, red under 90 / over 110), collective (0-100 %)
    GW, GH, BY, BHt = 190, 180, 22, 130
    g = Art(GW, GH)
    g.text(GW / 2, 8, 'ENGINE / ROTOR', 9, NEON + (230,), 'mm', 0.2)
    for i, (cap, top) in enumerate((('TQ', 1.30), ('NR', 1.15), ('COL', 1.00))):
        x = 24 + i * 60
        g.rect(x - 2, BY - 2, x + 20, BY + BHt + 2, 2, outline=NEON + (200,), width=1.2)
        g.text(x + 9, BY + BHt + 14, cap, 11, NEON + (255,), 'mm', 0.16)
        yv = lambda f: BY + BHt - BHt * f / top
        for f in [q / 10.0 for q in range(0, int(top * 10) + 1)]:
            g.line([(x - 8, yv(f)), (x - 3, yv(f))], NEON + (200,), 1.0 if (round(f * 10) % 5) else 1.6)
        if cap == 'TQ': g.line([(x - 10, yv(1.0)), (x + 24, yv(1.0))], RED + (255,), 2.0)
        if cap == 'NR':
            g.rect(x + 22, yv(1.05), x + 26, yv(0.95), fill=NEON + (255,))
            g.line([(x - 10, yv(0.9)), (x + 24, yv(0.9))], RED + (255,), 1.6); g.line([(x - 10, yv(1.1)), (x + 24, yv(1.1))], RED + (255,), 1.6)
    halo(g, 1.6, 130); g.glow(1.0, 0.35, NEON); g.save(D, 'hm_gauges')
    for nm, top, red in (('tq', 1.30, 1.0), ('nr', 1.15, 9), ('col', 1.0, 9)):
        f = Art(18, BHt)
        n = 26
        for i in range(n):
            frac = (i + 1) / float(n) * top; y1 = BHt - i * BHt / float(n); y0 = y1 - BHt / float(n) + 1.2
            col = RED if frac > red + 1e-6 else NEON
            f.rect(0, y0, 18, y1, fill=col + (235,))
        frames_v(D, f, nm, 20)
    s = Art(170, 30)                                          # slip indicator: a tube with two lubber lines
    s.rect(2, 4, 168, 26, 11, outline=NEON + (220,), width=1.6)
    s.line([(85 - 14, 1), (85 - 14, 29)], NEON + (255,), 1.8); s.line([(85 + 14, 1), (85 + 14, 29)], NEON + (255,), 1.8)
    halo(s, 1.6, 130); s.save(D, 'hm_slip')
    s = Art(22, 22); s.circ(11, 11, 9, fill=NEON + (255,), outline=(10, 30, 14, 255), width=1.4); halo(s, 1.2, 150); s.save(D, 'hm_ball')
    for nm, txt, on in (('hm_hold_off', 'R  HOVER HOLD', False), ('hm_hold_on', 'R  HOVER HOLD', True),
                        ('hm_v_cockpit', 'F  COCKPIT', True), ('hm_v_chase', 'F  CHASE', True)):
        l = Art(150, 30)
        if on and nm.startswith('hm_hold'):
            l.rect(1, 1, 149, 29, 3, fill=NEON + (235,)); l.text(75, 15.5, txt, 12, (8, 30, 12, 255), 'mm', 0.08)
        else:
            l.rect(1, 1, 149, 29, 3, outline=NEON + (255,), width=1.4)
            l.text(75, 15.5, txt, 12, NEON + (255,), 'mm', 0.08)
            halo(l, 1.4, 120)
        l.save(D, nm)
    h_ = Art(580, 28)      # (overhaul 4 integration: 80 px wider for the weapon line 'RKT 4   GUN 400   MSL 4' / 'BRG 16 ...')
    h_.text(8, 14.5, 'AIRFRAME', 11, NEON + (255,), 'lm', 0.2)
    h_.rect(92, 4, 320, 24, 2, outline=NEON + (200,), width=1.2)
    halo(h_, 1.6, 140); h_.save(D, 'hm_hpframe')


def bezel():
    """the ring round the horizon: black anodised metal with a worn lip, four screws, inner shadow and the glass glint"""
    a = Art(G, G); n = int(G * a.s)
    yy, xx = np.mgrid[0:n, 0:n] / float(n)
    dx, dy = xx - 0.5, yy - 0.5
    r = np.hypot(dx, dy) * 2; ang = np.arctan2(dy, dx)
    inner = 0.84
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


def ai_pointer():
    a = Art(G, G); c = G / 2.0; R = G * 0.5 * 0.84
    a.poly([(c, c - R + 1), (c - 4.5, c - R + 11), (c + 4.5, c - R + 11)], fill=AMBER + (255,), outline=(20, 14, 6, 255), width=0.6)
    return a


def art_fly(D):
    """what the WARFARE dash (warfare/hud_art.py cockpit) is built on: needles, horizon cards, the horizon's bezel, the heading tape"""
    needle().save(D, 'g_needle')
    for k in range(21): ai_disc((k - 10) * 2 * AI_PPD).save(D, 'ai_%d' % k)
    ai_pointer().save(D, 'ai_ptr'); bezel().save(D, 'g_bezel_ai')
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

# ================================================================ layout + css
# pictures earlier passes wrote that nothing names any more (the overhaul 1 objective strip replaced them)
RETIRED = re.compile(r'^(flag_(n|t|ct|warn|here)|flagcap_(t|ct)_\d+|flag_l_[a-e]|pl_req|req_ready|pl_aid|aid_(ready|wait)|pl_prompt|pl_toast|g_asi|g_vsi|g_needle_vsi|g_blank)\.png$')   # (o4: req row, aid pill; round 10: the wide plates, the dash's dead wells)
# the animation names (bare in animation-name, single-quoted in @keyframes: the form every HUD that loads clean in CS2 uses;
# pass 2 quoted animation-name, the most likely cause of the Panorama css error, docs/OVERHAUL_1_FINDINGS.json hud-panorama)
KEYFRAMES = {
    'wfpulse': '0% { opacity: 1.0; } 50% { opacity: 0.62; } 100% { opacity: 1.0; }',
    'mvblink': '0% { opacity: 1.0; } 50% { opacity: 0.3; } 100% { opacity: 1.0; }',
    # the announcement drops in: two identical copies, alternated by the script (an animation replays only when its name changes)
    'mvpop1': '0% { opacity: 0.0; transform: translatey(-28px); } 55% { opacity: 1.0; transform: translatey(5px); } 100% { opacity: 1.0; transform: translatey(0px); }',
    'mvpop2': '0% { opacity: 0.0; transform: translatey(-28px); } 55% { opacity: 1.0; transform: translatey(5px); } 100% { opacity: 1.0; transform: translatey(0px); }',
}


def build(out, art=True):
    D = os.path.join(out, 'panorama/images/custom_game/mv'); os.makedirs(D, exist_ok=True)
    if art:
        art_overhaul(D); art_o2(D); art_fly(D); art_board(D)
        hud_art.draw(D, FLAGS, INFO_W, INFO_H, SECOND_LABELS, SIZES())      # every plate, badge, bar, dial and title picture
        for f in os.listdir(D):
            if RETIRED.match(f): os.remove(os.path.join(D, f))
    h = panorama.Hud(img_url=IMG, img_dir=D, place_prefix='q')
    R = h.rule
    url = lambda n: 'url("%s%s")' % (IMG, 'board_png.vtex' if n == 'board' else n + '.png')      # the map board has its own lossless .vtex (render_board.py): a picture only a css names comes out as DXT5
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

    def btn(id_, x, y, w, hh):
        """(PT9 issue 1c) a click target: a <Button> with NO hittest attribute (CS2 rejects the whole layout for one: cs2-gotchas
        g-2d9b20), transparent, a faint tint under the cursor, collapsed (not clickable) unless its top-level box is shown"""
        return '<Button id="%s" class="ClsBtn %s" />' % (id_, pin(x, y, w, hh))

    def lab(id_, x, y, w, hh, size, color=CREAM, align='left', cls='', top=None, **more):
        """a live text. y = where its box would start in the old face; the box moves up and grows for this one (top: exactly there).
        Colour and shadow sit on the label itself: in '.Screen Label' (a class and a type) they would beat every one of them"""
        y = max(0, y - int(round(FONT_UP * size))) if top is None else top
        more = dict(dict(text_shadow=SHADOW), **more)
        c = pin(x, y, w, max(hh, int(math.ceil(FONT_LINE * size))), font_size='%dpx' % size, color=HEXC(color), text_align=align, **more)
        return P(id_, (cls + ' ' + c).strip(), tag='Label', extra='text="{s:v}"')

    BLINK = dict(animation_name='mvblink', animation_iteration_count='infinite')
    R('.HudWrap', width='100%', height='100%')
    R('.Screen', width='100%', height='1080px')
    # (no white-space here: pass 2's `white-space: nowrap` is in no HUD known to load clean; every Label is sized for its text)
    R('.Screen Label', font_family=FONT, font_weight='bold')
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
    TW_ = OBJ_TK_W; TL, TX = 6, OBJ_W - 6 - TW_
    kids = [img('pl_obj', 0, 0, OBJ_W, OBJ_TAB_Y + OBJ_TAB_H),
            lab('mv_tk_t', TL, 0, TW_, 41, 28, TCOL, 'center', 'Tk', top=11 + OBJ_PAD), lab('mv_tk_ct', TX, 0, TW_, 41, 28, CTCOL, 'center', 'Tk', top=11 + OBJ_PAD),
            P('mv_tkbar_t', 'Pic TkT ' + pic('tk_t_20') + ' ' + pin(TL + 4, 48 + OBJ_PAD, TW_ - 8, 7)),
            P('mv_tkbar_ct', 'Pic TkCT ' + pic('tk_ct_20') + ' ' + pin(TX + 4, 48 + OBJ_PAD, TW_ - 8, 7)),
            img('obj_me', TL + (TW_ - 92) // 2, OBJ_BAR - 1, 92, 12, 'ObjMe ObjMeT'), img('obj_me', TX + (TW_ - 92) // 2, OBJ_BAR - 1, 92, 12, 'ObjMe ObjMeCT'),
            lab('mv_phase', (OBJ_W - OBJ_TAB_W) // 2, 0, 98, 20, 13, CREAM, 'right', 'Phase', top=OBJ_TAB_Y + 2, letter_spacing='0.5px'),     # (o2: ROUND OVER fits)
            lab('mv_clock', OBJ_W // 2 + 9, 0, 80, 25, 17, CREAM, 'left', top=OBJ_TAB_Y - 1, letter_spacing='0.5px')]
    # bleeding: chevrons beside the number and a soft pulse; the number itself never goes out
    R('.Tk.bleed', color='#fff2d8', background_image=url('tk_bleed'), background_size='100% 100%', background_repeat='no-repeat', animation_duration='0.9s',
      animation_name='wfpulse', animation_iteration_count='infinite')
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
    for c in ('FlagWarn', 'FlagHere', 'CapBox', 'CapWarn', 'CapDef'): R('.' + c, opacity='0', transition_property='opacity', transition_duration='0.2s')
    for c in ('contest', 'defend'): R('.Flag.%s .FlagWarn' % c, opacity='1', animation_duration='0.7s', **BLINK)
    R('.Flag.contest .CapWarn', opacity='1'); R('.Flag.defend .CapDef', opacity='1')
    R('.Flag.here .FlagHere', opacity='1'); R('.Flag.here .CapBox', opacity='1')
    # (round 10) the big ring only while something happens to the flag; a quiet one is lit in the strip and named in the prompt
    R('.Flag.here.cap0 .CapBox', opacity='0'); R('.Flag.here.contest .CapBox', opacity='1'); R('.Flag.here.defend .CapBox', opacity='1')
    # the state tag takes its colour from the flag's own classes: the side at it, grey while nothing is taken yet, the warning last (same weight: the later rule wins)
    R('.Flag.capt_t .FSt', color=HEXC(TCOL)); R('.Flag.capt_ct .FSt', color=HEXC(CTCOL)); R('.Flag.cap0 .FSt', color=HEXC(GREY)); R('.Flag.contest .FSt', color='#ff9a7a'); R('.Flag.defend .FSt', color='#ff9a7a')
    BD, BX, CW, CR = OBJ_BADGE, (OBJ_CELL - OBJ_BADGE) // 2, OBJ_CAP_W, OBJ_CAP_R
    for i, (l, name) in enumerate(FLAGS):
        x0 = OBJ_X0 + i * OBJ_CELL
        slot = P(None, pin(x0, 0, OBJ_CELL, OBJ_BAR), [
            P(None, 'Pic FlagBg ' + pin(BX, 2 + OBJ_PAD, BD, BD)), img('fr_track', BX, 2 + OBJ_PAD, BD, BD),
            P(None, 'Pic FlagRing ' + pin(BX, 2 + OBJ_PAD, BD, BD)), img('fl_l_' + l, BX, 2 + OBJ_PAD, BD, BD),
            img('fr_here', BX, 2 + OBJ_PAD, BD, BD, 'FlagHere'), img('fr_warn', BX, 2 + OBJ_PAD, BD, BD, 'FlagWarn'),      # the contest dashes over the you-are-here ring
            img('fn_' + l, 0, 50 + OBJ_PAD, OBJ_CELL, 14),
            lab('mv_fst_' + l, 0, 0, OBJ_CELL, 18, 12, CREAM, 'center', 'FSt', top=60 + OBJ_PAD)])      # (no letter-spacing: CONTESTED fits 74 px)
        capbox = P(None, 'CapBox ' + pin((OBJ_W - CW) // 2, OBJ_CAP_Y, CW, CR + 22), [
            P(None, 'Pic CapRing ' + pin((CW - CR) // 2, 0, CR, CR)), img('cap_core_' + l, (CW - CR) // 2, 0, CR, CR),
            img('cap_name_' + l, 0, CR + 2, CW, 19), img('cap_contest', 0, CR + 2, CW, 19, 'CapWarn'), img('cap_defend', 0, CR + 2, CW, 19, 'CapDef')])
        kids.append(P('mv_flag_' + l, 'Flag ' + pin(0, 0, OBJ_W, OBJ_H), [slot, capbox]))
    objective = P('mv_obj', 'Box Obj ' + pin(None, OBJ_Y, OBJ_W, OBJ_H, center=True), kids)      # (goes in after mv_fly: over the pilot's pitch ladder)
    # ---------------------------------------------------------------- event feed (HUD additions): top right, under CS2's kill feed
    R('.Feed', background_image=url('feed_n'), background_size='100% 100%', padding='0px 34px 0px 0px', font_size='16px', text_align='right',
      color=HEXC(CREAM), letter_spacing='0.5px', text_shadow='0px 0px 4px 2.0 #000000e0')      # (34 px at the right: the gain / loss mark has its own cell)
    R('.Feed.feed_good', color=HEXC(FEED_GOOD), background_image=url('feed_good'))
    R('.Feed.feed_bad', color=HEXC(FEED_BAD), background_image=url('feed_bad'))
    for k in range(1, 4):
        body.append(P('mv_feed_%d' % k, 'Box Feed ' + pin(None, FEED_Y + (k - 1) * FEED_DY, FEED_W, FEED_H, right=24),
                      tag='Label', extra='text="{s:v}"'))

    # ---------------------------------------------------------------- briefing card (lobby), role card (right), help popup (right)
    # overhaul 4 (playtest of mv-1.0.1: "ROUND 1" lay over the role card in the middle of the screen): a compact card under the
    # centre band and above CS2's chat on 4:3 (y 600). Left: the class, the weapon, the class picker; right: the countdown, the deploy point.
    # (PT9 1c) the buttons of the clickable class menu: collapsed unless their box is shown; under the cursor a faint amber tint
    R('.ClsBtn', visibility='collapse', background_color='#00000000')
    R('.Box.show .ClsBtn', visibility='visible')
    R('.ClsBtn:hover', background_color='#ffb43233')
    body.append(P('mv_brief', 'Box ' + pin(None, BRIEF_Y, BRIEF_W, BRIEF_H, center=True), [
        img('pl_brief', 0, 0, BRIEF_W, BRIEF_H),
        lab('mv_brief_role', 18, 8, 276, 36, 28, AMBER, 'left', letter_spacing='1px'),
        lab('mv_brief_l1', 20, 46, 276, 24, 17, CREAM, 'left', letter_spacing='0.5px'),
        lab('mv_brief_l2', 20, 79, 276, 20, 13, GREY, 'left', letter_spacing='0.5px'),
        lab('mv_brief_count', 306, 12, 240, 32, 22, AMBER, 'center', letter_spacing='0.5px'),
        lab('mv_brief_spawn', 301, 54, 247, 22, 15, CREAM, 'center', letter_spacing='0.5px'),
        btn('mv_brief_bsp', 301, 49, 247, 30)]))
    # right column, under the event feed; clear of the briefing card on 4:3 (1440: brief 440-1000, info 1100-1420). The armory
    # is the one long list here: up to 5 lines on the short plate; from the sixth on (`tall`) the plate for INFO_ROWS lines
    for k in range(1, INFO_ROWS + 1): R('.Info.hl%d .InfoHl%d' % (k, k), opacity='1')      # the armory's selected line, lit as in the class menu
    R('.InfoTall', opacity='0'); R('.Info.tall .InfoTall', opacity='1'); R('.Info.tall .InfoShort', opacity='0')
    foot_y = lambda n: INFO_H[n] - 26
    body.append(P('mv_info', 'Box Info ' + pin(None, 290, INFO_W, INFO_H[INFO_ROWS], right=20), [
        img('pl_info', 0, 0, INFO_W, INFO_H[5], 'InfoShort'), img('pl_info_tall', 0, 0, INFO_W, INFO_H[INFO_ROWS], 'InfoTall'),
        *[img('cls_hl', 12, INFO_LY + (k - 1) * INFO_DY - 1, INFO_W - 24, 24, 'ClsHl InfoHl%d' % k) for k in range(1, INFO_ROWS + 1)],
        lab('mv_info_title', 20, 7, INFO_W - 36, 28, 19, AMBER, 'left', letter_spacing='1px')] +
        [lab('mv_info_l%d' % k, 18, INFO_LY + (k - 1) * INFO_DY, INFO_W - 34, 24, 16, CREAM) for k in range(1, INFO_ROWS + 1)] +
        [lab('mv_info_foot', 18, foot_y(5), INFO_W - 34, 20, 14, GREY)]))
    R('.Info.tall #mv_info_foot', margin_top='%dpx' % (foot_y(INFO_ROWS) - int(round(FONT_UP * 14))))
    # !help / !controls pages (overhaul 1): a compact card in the same place
    body.append(P('mv_help', 'Box ' + pin(None, 290, HELP_W, HELP_H, right=20), [
        img('pl_help', 0, 0, HELP_W, HELP_H), lab('mv_help_title', 20, 6, HELP_W - 40, 26, 17, AMBER, 'left', letter_spacing='0.5px')] +
        [lab('mv_help_l%d' % k, 18, 42 + (k - 1) * 26, HELP_W - 32, 22, 15, CREAM) for k in range(1, 6)] +
        [lab('mv_help_foot', 18, HELP_H - 24, HELP_W - 32, 20, 13, GREY)]))
    # ---------------------------------------------------------------- class popup (overhaul 2): bottom centre, never clipped
    # (playtest: the class card in the right column cut its lines off). hl1..hl6 light the line of the reader's own class.
    R('.ClsHl', opacity='0')
    for k in range(1, CLS_LINES + 1): R('.Cls.hl%d .ClsHl%d' % (k, k), opacity='1')
    body.append(P('mv_cls', 'Box Cls ' + pin(None, CLS_Y, CLS_W, CLS_H, center=True), [
        img('pl_cls', 0, 0, CLS_W, CLS_H), lab('mv_cls_title', 28, 7, CLS_W - 56, 28, 19, AMBER, 'left', letter_spacing='1px')] +
        [img('cls_hl', 12, CLS_LY + (k - 1) * CLS_DY - 1, CLS_W - 24, CLS_DY - 1, 'ClsHl ClsHl%d' % k) for k in range(1, CLS_LINES + 1)] +
        [lab('mv_cls_l%d' % k, 28, CLS_LY + (k - 1) * CLS_DY, CLS_W - 56, CLS_DY - 2, 16, CREAM) for k in range(1, CLS_LINES + 1)] +
        [lab('mv_cls_foot', 24, CLS_H - 23, CLS_W - 48, 20, 13, GREY, 'center', letter_spacing='0.5px')] +
        # (PT9 1c) the first lines are CONFIG.GAME.CLASS_ORDER (classMenuLines): one button over each, mv_cls_b<n> = CLASS_ORDER[n - 1]
        [btn('mv_cls_b%d' % k, 12, CLS_LY + (k - 1) * CLS_DY - 1, CLS_W - 24, CLS_DY - 1) for k in range(1, CLS_BUTTONS + 1)]))
    # ---------------------------------------------------------------- missile tone box (overhaul 2): SEEKER / LOCK over the crosshair
    R('.Msl.ms_seek .MslBg', background_image=url('msl_seek')); R('.Msl.ms_lock .MslBg', background_image=url('msl_lock'))
    R('.Msl.ms_seek .MslTxt', color=HEXC(AMBER)); R('.Msl.ms_lock .MslTxt', color=HEXC((255, 244, 236)), animation_duration='0.5s', **BLINK)
    body.append(P('mv_msl', 'Box Msl ' + pin(None, MSL_Y, MSL_W, MSL_H, center=True), [
        P(None, 'Pic MslBg ' + pic('msl_seek') + ' ' + pin(0, 0, MSL_W, MSL_H)),
        lab('mv_msl_txt', 10, 0, MSL_W - 20, 21, 14, AMBER, 'center', 'MslTxt', top=0, letter_spacing='0.5px')]))
    # ---------------------------------------------------------------- banner, announcement, toast, prompt, hold
    body.append(P('mv_banner', 'Box ' + pin(None, 368, 460, 72, center=True), [
        img('pl_banner', 0, 0, 460, 72),
        lab('mv_banner_title', 0, 6, 460, 42, 29, AMBER, 'center', letter_spacing='2px'),
        lab('mv_banner_sub', 0, 45, 460, 22, 15, CREAM, 'center', letter_spacing='0.5px')]))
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
    for t, _ in hud_art.words(FLAGS, SECOND_LABELS): R('.AnWord.w_' + hud_art.slug(t), background_image=url('an_w_' + hud_art.slug(t)))
    for t, _ in hud_art.ENDS: R('.EndWord.w_' + hud_art.slug(t), background_image=url('end_w_' + hud_art.slug(t)))
    R('.Ann.pop1 .AnBody', animation_name='mvpop1', animation_duration='0.45s')
    R('.Ann.pop2 .AnBody', animation_name='mvpop2', animation_duration='0.45s')
    body.append(P('mv_announce', 'Box Ann ' + pin(None, ANN_Y, ANN_W, ANN_H, center=True), [
        P(None, 'AnBody ' + pin(0, 0, ANN_W, ANN_H), [
            img('pl_ann', 0, 0, ANN_W, ANN_H), P(None, 'Pic AnTone ' + pin(0, 0, ANN_W, ANN_H)),
            P(None, 'Pic AnEm ' + pin(24, 15, 64, 64)), P(None, 'Pic AnLtr ' + pin(24, 15, 64, 64)),
            P('mv_an_word', 'Pic AnWord ' + pin(94, 15, 353, 36)),       # a known title as a picture (70_hud.js hudTitle), else the live label
            lab('mv_an_title', 94, 13, 353, 38, 26, CREAM, 'center', 'AnTitle', top=13, letter_spacing='1px', text_shadow='0px 2px 6px 2.5 #000000'),
            lab('mv_an_sub', 94, 56, 353, 24, 16, CREAM, 'center', letter_spacing='0.5px')])]))
    # (round 10) a message's one plate was 480 / 560 px wide for "HOLDING C" (100 px of text): three plates, the script lights the one that fits
    R('.MsgPl0', opacity='0'); R('.MsgPl1', opacity='0'); R('.MsgPl2', opacity='1')                # (no class yet: the widest)
    for i in range(3):
        for j in range(3): R('.Msg.w%d .MsgPl%d' % (i, j), opacity='1' if i == j else '0')

    def message(id_, text_id, y, ws, hh, plate, col, top):
        W_ = ws[-1]
        body.append(P(id_, 'Box Msg ' + pin(None, y, W_, hh, center=True), [img('%s_%d' % (plate, i), (W_ - w) // 2, 0, w, hh, 'MsgPl%d' % i) for i, w in enumerate(ws)] +
                      [lab(text_id, 4, 0, W_ - 8, hh - 2, MSG_FONT, col, 'center', top=top, letter_spacing='%gpx' % MSG_LS)]))
    message('mv_toast', 'mv_toast_text', TOAST_Y, TOAST_W, TOAST_H, 'pl_toast', AMBER, 1)
    message('mv_prompt', 'mv_prompt_text', PROMPT_Y, PROMPT_W, PROMPT_H, 'pl_prompt', (255, 255, 255), 0)
    for n in range(21): R('.HoldFill.p%d' % n, background_image=url('hold_%d' % n))
    body.append(P('mv_hold', 'Box ' + pin(None, HOLD_Y, HOLD_W, HOLD_H, center=True), [
        img('pl_hold', 0, 0, HOLD_W, HOLD_H), lab('mv_hold_text', 6, 0, HOLD_W - 12, 18, 12, AMBER, 'center', top=0, letter_spacing='1px'),
        P('mv_hold_bar', 'Pic HoldFill ' + pic('hold_0') + ' ' + pin(12, 20, HOLD_W - 24, 6))]))
    # ---------------------------------------------------------------- status box (left, under CS2's radar)
    # (round 10: class and points, no weapon (CS2 names it in the corner), up for a few seconds when one of them changes)
    body.append(P('mv_status', 'Box ' + pin(24, 336, TAG_W, TAG_H), [
        img('pl_status', 0, 0, TAG_W, TAG_H), lab('mv_st_role', 12, 0, TAG_W - 14, 20, 13, AMBER, 'left', top=0, letter_spacing='0.5px')]))
    # ---------------------------------------------------------------- gun box (bottom right): name, belt (HUD addition), heat
    for n in range(11): R('.HeatFill.ht%d' % n, background_image=url('heat_%d' % n))
    R('.GunHot', opacity='0')
    R('.Gun.hot .GunHot', opacity='1', animation_duration='0.5s', **BLINK)
    body.append(P('mv_gun', 'Box Gun ' + pin(None, GUN_Y, GUN_W, GUN_H, right=24), [
        img('pl_gun', 0, 0, GUN_W, GUN_H), img('gun_hot', 0, 0, GUN_W, GUN_H, 'GunHot'),      # the red overlay under the text, not over it
        lab('mv_gun_name', 14, 6, GUN_W - 28, 26, 17, AMBER, 'left', letter_spacing='0.5px'),
        lab('mv_gun_ammo', 14, 30, 120, 21, 14, CREAM, 'left', letter_spacing='0.5px'),
        P('mv_gun_heat', 'Pic HeatFill ' + pic('heat_0') + ' ' + pin(56, 55, 170, 10))]))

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
    R('.Fly.seat_gunner .Dash', opacity='1'); R('.Fly.seat_rider .Dash', opacity='1')
    R('.Dash', opacity='1', transition_property='opacity', transition_duration='0.2s'); R('.Fly.seat_pilot .Dash', opacity='0')
    HALO = '0px 0px 5px 4.0 #000000'                         # read-outs with no plate behind them
    glow = dict(text_shadow='0px 0px 5px 1.5 #8aa86090')

    horizon = P(None, pin(GX[0], GY, GD, GD), [
        P('mv_ai_roll', 'Rot ' + pin(0, 0, GD, GD), [
            P('mv_ai_pitch', 'Pic AiPitch ' + pic('ai_10') + ' ' + pin(0, 0, GD, GD)),
            img('ai_ptr', 0, 0, GD, GD)]),
        img('g_bezel_ai', 0, 0, GD, GD)])
    altim = P(None, pin(GX[1], GY, GD, GD), [
        img('g_alt', 0, 0, GD, GD), P('mv_n_alt', 'Rot ' + pic('g_needle') + ' ' + pin(0, 0, GD, GD)),
        lab('mv_alt_txt', GD // 2 - 25, 0, 50, 20, 14, PHOS, 'center', top=GD // 2 - 32, **glow), img('g_bezel', 0, 0, GD, GD)])      # the number over its needle
    dash = P(None, 'Dash ' + pin(None, 992 - DASH_H, DASH_W, DASH_H, center=True), [
        img('dash', 0, 0, DASH_W, DASH_H),
        P('mv_heli_hp', 'Pic HpFill ' + pic('hp_20') + ' ' + pin(HPX, HPY, HPW, 10)),
        P('mv_rtb', 'Pic RtbOn ' + pic('rtb_on') + ' ' + pin(RTBX, RTBY, 54, 22)), horizon, altim])
    tz = lambda v: int(round(v * TZ))
    tape = P(None, pin(None, 104, tz(TAPE_WIN + 24), tz(86), center=True), [      # right under the strip's clock tab
        P('mv_hdg', 'Pic Tape ' + pic('tape_0') + ' ' + pin(tz(12), tz(12), tz(TAPE_WIN), tz(TAPE_H))),
        img('tape_frame', 0, 0, tz(TAPE_WIN + 24), tz(86)),
        lab('mv_hdg_txt', tz(TAPE_WIN + 24) // 2 - 36, 0, 72, 24, 16, AMBER, 'center', top=tz(TAPE_H + 20), letter_spacing='1px')])
    crew = P(None, pin(None, GUN_Y - 10 - 165, 236, 165, right=24), [img('pl_crew', 0, 0, 236, 165)] +
             [lab('mv_seat_%d' % k, 14, 36 + (k - 1) * 21, 214, 20, 14, CREAM, 'left', 'Seat') for k in range(1, 7)])
    info = P('mv_fly_info', pin(None, 748, 700, 25, center=True, font_size='16px', color=HEXC(AMBER), text_align='center', letter_spacing='1px', text_shadow=HALO), tag='Label', extra='text="{s:v}"')
    # -- the helmet sight. Roll: x0..x143 = rotateZ((N - 72) x 2.5deg), signed so level flight never crosses the 0 / 360 seam (the
    #    transition would spin the ladder a full turn: fix pass 16 Dec; class names shared with the board / sights). Pitch: y0..y70 = the
    #    ladder moved (N - 35) x HMD_PPD px (N = 35 - pitch in Source degrees, nose up = horizon down), conformal at FOCAL 720. hide: the
    #    camera looks further up / down than the ladder reaches. Bank: a fixed scale over the centre and a pointer turned by the bank
    #    (the cockpit view does not roll, so the ladder stays level with the world there and the bank reads off this scale)
    R('.Hmd', opacity='0', transition_property='opacity', transition_duration='0.2s'); R('.Fly.seat_pilot .Hmd', opacity='1')
    R('.HmRoll', transition_property='transform', transition_duration='0.1s', transition_timing_function='linear')
    for n in range((HMD_ROLL_STEPS + SPLIT - 1) // SPLIT): R('.HmRoC.x%d' % n, transform='rotateZ(%gdeg)' % ((n * SPLIT - HMD_ROLL_STEPS // 2) * 360.0 / HMD_ROLL_STEPS))
    for n in range(SPLIT): R('.HmRoF.x%d' % n, transform='rotateZ(%gdeg)' % (n * 360.0 / HMD_ROLL_STEPS))
    R('.HmRoC', overflow='noclip noclip'); R('.HmLadC', overflow='noclip noclip')
    R('.HmLadC', transition_property='transform', transition_duration='0.1s', transition_timing_function='linear')
    R('.HmLadder', background_image=url('hm_ladder'), transition_property='transform', transition_duration='0.1s', transition_timing_function='linear')
    for n in range((2 * HMD_PITCH + SPLIT) // SPLIT): R('.HmLadC.y%d' % n, transform='translatey(%.1fpx)' % ((n * SPLIT - HMD_PITCH) * HMD_PPD))
    for n in range(SPLIT): R('.HmLadder.y%d' % n, transform='translatey(%.1fpx)' % (n * HMD_PPD))
    R('.HmLadC.hide', opacity='0')
    R('.VsiPtr', transition_property='transform', transition_duration='0.15s')
    for n in range(21): R('.VsiPtr.p%d' % n, transform='translatey(%dpx)' % ((10 - n) * 11))
    for nm, cls in (('tq', 'TqFill'), ('nr', 'NrFill'), ('col', 'ColFill')):
        for n in range(21): R('.%s.w%d' % (cls, n), background_image=url('%s_%d' % (nm, n)))
    R('.SlipBall', transition_property='transform', transition_duration='0.15s')
    for n in range(21): R('.SlipBall.p%d' % n, transform='translatex(%dpx)' % ((n - 10) * 6))
    R('.HmHold', opacity='0'); R('.HmHold.on', opacity='1')
    R('.HmView.v_cockpit', background_image=url('hm_v_cockpit')); R('.HmView.v_chase', background_image=url('hm_v_chase'))
    R('.HmWarn', background_image=url('hm_warn'), background_size='100% 100%', opacity='0')
    R('.HmWarn.on', opacity='1', animation_duration='0.7s', **BLINK)
    hmt = dict(text_shadow='0px 0px 3px 3.0 #000000d0'); hmh = dict(text_shadow=HALO); GLASS = '#12140ca8'      # dark glass behind the read-outs that stand over sky
    C2 = HMD_W // 2
    hmd = P(None, 'Hmd ' + pin(None, 0, HMD_W, 1080, center=True), [
        P('mv_hm_roll', 'HmRoll HmRoC ' + pin(C2 - 460, 80, 920, 920), [P('mv_hm_rollf', 'HmRoll HmRoF ' + pin(0, 0, 920, 920), [P('mv_hm_pitch', 'HmLadC ' + pin(200, 0, 520, 920), [P('mv_hm_pitchf', 'Pic HmLadder ' + pin(0, 0, 520, 920))])])]),
        img('hm_bank', C2 - HMD_BANK_R - 30, 540 - HMD_BANK_R - 30, 2 * HMD_BANK_R + 60, 150),
        P('mv_hm_bank', 'HmRoll HmRoC ' + pin(C2 - HMD_BANK_R, 540 - HMD_BANK_R, 2 * HMD_BANK_R, 2 * HMD_BANK_R), [P('mv_hm_bankf', 'Pic HmRoll HmRoF ' + pic('hm_bank_ptr') + ' ' + pin(0, 0, 2 * HMD_BANK_R, 2 * HMD_BANK_R))]),
        img('hm_box_ias', C2 - 390, 500, 120, 66), lab('mv_hm_ias', C2 - 390, 518, 120, 46, 32, HUDG, 'center'),
        img('hm_box_alt', C2 + 270, 500, 120, 66), lab('mv_hm_alt', C2 + 270, 518, 120, 46, 32, HUDG, 'center'),
        lab('mv_hm_vs', C2 + 270, 570, 120, 26, 17, HUDG, 'right', background_color=GLASS, padding='0px 9px 0px 0px', **hmt),
        P(None, pin(C2 + 400, 420, 36, 240), [img('hm_vsi', 0, 0, 36, 240), P('mv_hm_vsi', 'Pic VsiPtr ' + pic('hm_vsi_ptr') + ' ' + pin(0, 112, 36, 16))]),
        P(None, pin(C2 - 384, 600, 190, 202, background_color=GLASS), [      # (its left edge clears CS2's chat: x 576)
            img('hm_gauges', 0, 0, 190, 180),
            P('mv_hm_tq', 'Pic TqFill ' + pic('tq_0') + ' ' + pin(24, 22, 18, 130)),
            P('mv_hm_nr', 'Pic NrFill ' + pic('nr_0') + ' ' + pin(84, 22, 18, 130)),
            P('mv_hm_coll', 'Pic ColFill ' + pic('col_0') + ' ' + pin(144, 22, 18, 130)),
            lab('mv_hm_tq_txt', 0, 178, 66, 22, 18, HUDG, 'center', **hmh), lab('mv_hm_nr_txt', 60, 178, 66, 22, 18, HUDG, 'center', **hmh)]),
        P(None, pin(C2 - 240, 292, 480, 30), [lab('mv_hm_warn%d' % (k + 1), k * 163, 0, 154, 30, 17, (255, 240, 216), 'center', 'HmWarn', letter_spacing='1px', text_shadow='0px 0px 0px 0.0 #00000000')
                                             for k in range(3)]),
        # (round 10) under the toast (712-744) and the info line (748-773)
        P(None, pin(C2 - 85, 775, 170, 30), [img('hm_slip', 0, 0, 170, 30), P('mv_hm_slip', 'Pic SlipBall ' + pic('hm_ball') + ' ' + pin(74, 4, 22, 22))]),
        P(None, pin(C2 + 192, 778, 120, 24), [img('hm_hold_off', 0, 0, 120, 24), P('mv_hm_hold', 'Pic HmHold ' + pic('hm_hold_on') + ' ' + pin(0, 0, 120, 24))]),
        P('mv_hm_view', 'Pic HmView ' + pin(C2 + 192, 750, 120, 24)),
        P(None, pin(C2 - 384, 808, 696, 28, background_color=GLASS), [img('hm_hpframe', 0, 0, 580, 28), P('mv_hm_hp', 'Pic HpFill ' + pic('hp_20') + ' ' + pin(96, 7, 220, 14)),
                                              lab('mv_hm_wpn', 336, 0, 352, 25, 16, HUDG, 'left', top=0, letter_spacing='0px', **hmt)])])
    body.append(P('mv_fly', 'Box Fly Full', [hmd, tape, info, dash, crew]))
    body.append(objective)

    # ---------------------------------------------------------------- artillery board
    R('.MCol', overflow='noclip', opacity='0', transition_property='transform', transition_duration='0.08s')
    R('.MCol.on', opacity='1')
    R('.MSq', background_size='100% 100%', overflow='noclip', transition_property='transform', transition_duration='0.08s')
    for n in range(BOARD_STEPS):
        t = int(round((n + 0.5) * STEP - MK / 2))
        R('.MCol.x%d' % n, transform='translatex(%dpx)' % t); R('.MSq.y%d' % n, transform='translatey(%dpx)' % t)
    # (STEP2) the reticle and the impacts, classes of their own: .MCo > .MCoF (columns) > .MRo > .MRoF (rows, with the picture); coarse + fine = (n + 0.5) x STEP - MK / 2
    R('.MCo', overflow='noclip', opacity='0', transition_property='transform', transition_duration='0.08s'); R('.MCo.on', opacity='1')
    for c_ in ('.MCoF', '.MRo'): R(c_, overflow='noclip', transition_property='transform', transition_duration='0.08s')
    R('.MRoF', background_size='100% 100%', overflow='noclip', transition_property='transform', transition_duration='0.08s')
    for a_, k_, fn in (('.MCo', 'x', 'translatex'), ('.MRo', 'y', 'translatey')):
        for n in range((BOARD_STEPS + SPLIT - 1) // SPLIT): R('%s.%s%d' % (a_, k_, n), transform='%s(%dpx)' % (fn, int(round((n * SPLIT + 0.5) * STEP - MK / 2))))
        for n in range(SPLIT): R('%sF.%s%d' % (a_, k_, n), transform='%s(%dpx)' % (fn, int(round(n * STEP))))
    R('.MCol.sel .MsnSq', background_image=url('m_msn_sel')); R('.MCol.sel .FlSq', background_image=url('m_fl_sel'))
    R('.Cep', background_size='100% 100%', opacity='0'); R('.Cep.on', opacity='1')
    for n in range(CEP_N): R('.Cep.cep%d' % n, background_image=url('cep%d' % n))
    R('.Lamp', opacity='0', transition_property='opacity', transition_duration='0.15s')
    for nm, lab_, col, lx, ly in LAMPS: R('.Board.lay_%s .Lamp_%s' % (nm, nm), opacity='1')
    R('.MCo.Old1.on', opacity='0.62'); R('.MCo.Old2.on', opacity='0.36')

    def mk(id_, kind, extra='', child=None):
        return P(id_, ' '.join(c for c in ('MCol', extra, pin(0, 0, MK, BOARD_PX)) if c),
                 [P(id_ + 'y', 'MSq %sSq %s %s' % (kind.capitalize(), pic('m_' + kind), pin(0, 0, MK, MK)), child)])
    def mk2(id_, kind, extra=''):
        col = pin(0, 0, MK, BOARD_PX); sq = pin(0, 0, MK, MK)
        return P(id_, ' '.join(c for c in ('MCo', extra, col) if c), [P(id_ + 'f', 'MCoF ' + col, [P(id_ + 'y', 'MRo ' + sq, [P(id_ + 'z', 'MRoF %sSq %s %s' % (kind.capitalize(), pic('m_' + kind), sq))])])])
    marks = [mk('mv_fl%d' % i, 'fl') for i in range(4)] + [mk('mv_msn%d' % i, 'msn') for i in range(5)] + \
            [mk2('mv_imp2', 'imp', 'Old2'), mk2('mv_imp1', 'imp', 'Old1'), mk2('mv_imp0', 'imp'), mk('mv_gpos', 'gpos'),
             mk('mv_lock', 'lock', child=[P('mv_cep', 'Cep ' + pin(0, 0, MK, MK))]), mk2('mv_ret', 'ret')]
    bmap = P(None, 'Pic Clip ' + pic('board') + ' ' + pin(MX, MY, BOARD_PX, BOARD_PX), marks + [img('board_glass', 0, 0, BOARD_PX, BOARD_PX)])
    side = [img('lamp_' + nm, SX + lx, MY + ly, 108, 32, 'Lamp Lamp_' + nm) for nm, lab_, col, lx, ly in LAMPS] + [
        lab('mv_b_gun', SX, MY + 94, 224, 30, 22, AMBER, 'left', letter_spacing='0px'),
        lab('mv_b_shell', SX, MY + 128, 224, 26, 19, CREAM),
        lab('mv_b_range', SX, MY + 174, 224, 28, 21, PHOS), lab('mv_b_grid', SX, MY + 206, 224, 28, 21, PHOS)]
    foot = [lab('mv_b_state', 24, FY + 1, 540, 30, 21, GREEN, 'left', letter_spacing='1px'),
            lab('mv_b_msn', BW - 24 - 300, FY + 4, 300, 26, 19, AMBER, 'right'),
            lab('mv_b_stats', 24, FY + 31, 540, 22, 16, GREY, 'left', letter_spacing='1px')]
    # y 208: below CS2's kill feed (ends ~y 190) at every width
    body.append(P('mv_board', 'Box Board ' + pin(None, BOARD_Y, BW, BH, center=True, off=70), [img('pl_board', 0, 0, BW, BH), bmap] + side + foot))

    # ---------------------------------------------------------------- win screen (inside CONQUEST.END_DELAY)
    for nm in ('t', 'ct', 'n'): R('.End.win_%s .EndBand' % nm, background_image=url('end_band_' + nm))
    R('.End.res_win .EndTitle', color=HEXC(FEED_GOOD)); R('.End.res_lose .EndTitle', color=HEXC(FEED_BAD)); R('.End.res_draw .EndTitle', color=HEXC(AMBER))
    R('.EndName.tm_t', color=HEXC(TCOL)); R('.EndName.tm_ct', color=HEXC(CTCOL))
    ends = [img('pl_end', 0, 0, END_W, END_H), P(None, 'Pic EndBand ' + pin(0, 0, END_W, 118)),
            P('mv_end_word', 'Pic EndWord ' + pin(100, 3, 500, 68)),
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
    R('.SColF', width=px(SB), height='1080px', overflow='noclip noclip', transition_property='transform', transition_duration='0.06s', transition_timing_function='linear')
    R('.SRowF', width=px(SB), height=px(SB), overflow='noclip noclip', transition_property='transform', transition_duration='0.06s', transition_timing_function='linear')
    for k in range((2 * S['NX'] + SPLIT - 1) // SPLIT): R('.SCol.x%d' % k, transform='translatex(%dpx)' % ((k * SPLIT - S['NX']) * S['STEP']))
    for k in range((2 * S['NY'] + SPLIT) // SPLIT): R('.SRow.y%d' % k, transform='translatey(%dpx)' % ((k * SPLIT - S['NY']) * S['STEP']))
    for k in range(SPLIT): R('.SColF.x%d' % k, transform='translatex(%dpx)' % (k * S['STEP'])); R('.SRowF.y%d' % k, transform='translatey(%dpx)' % (k * S['STEP']))
    R('.SArt', width=px(SB), height=px(SB), background_size='100% 100%', background_repeat='no-repeat')
    for k in PIPS: R('.SArt.P_' + k, background_image=url('pip_' + k))
    R('.SArt.far', opacity='0.45')
    R('.SArt.P_gun.edge', background_image=url('pip_edge')); R('.SArt.P_rkt.edge', background_image=url('pip_edge_rkt'))
    R('.SArt.P_msl.ms_seek', background_image=url('pip_msl_seek')); R('.SArt.P_msl.ms_lock', background_image=url('pip_msl_lock'))
    R('.SArt.P_msl.edge', background_image=url('pip_edge_msl'))       # (after ms_*: the same weight, the later rule wins)
    for k in range(8): R('.SArt.edge.d%d' % k, transform='rotateZ(%ddeg)' % (k * 45))
    marks_ = [P('mv_xhair', 'Xhair ' + pin(None, 540 - 36, 72, 72, center=True))]
    for k in PIPS + ('msl',): marks_.append(P('mv_p' + k, 'SCol', [P('mv_p%sf' % k, 'SColF', [P('mv_p%sy' % k, 'SRow', [P('mv_p%sz' % k, 'SRowF', [P('mv_p%sa' % k, 'SArt P_' + k)])])])]))
    body.append(P(None, 'SightLayer', marks_))

    body.append(h.preload(NAME, slides=SLIDES, radar=False, icon=True, prefix='MvPre'))
    h.hide_with_scoreboard('Box'); h.hide_with_scoreboard('SightLayer')
    dyn = r'^(show|on|me|hot|bleed|contest|defend|here|sel|far|edge|own_\w+|capt_\w+|cap\d+|p\d+|w\d+|a\d+|h\d+|d\d+|pit\d+|hp\d+|ht\d+|x\d+|y\d+|cep\d+|' \
          r'lay_\w+|seat_\w+|feed_\w+|xh_\w+|pop\d|an_\w+|bd_\w+|ltr_\w+|win_\w+|res_\w+|tm_\w+|ph_\w+|me_\w+|v_\w+|hl\d+|ms_\w+|w_\w+|tall)$'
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
        if f[2] == 'button': e['button'] = True; continue            # (PT9 1c) a <Button> click target: no classes, no text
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
        if e.get('button') and tags[i] != 'Button': prob.append('%s must be a <Button>' % i)
        if e['text'] and (tags[i] != 'Label' or not re.search(r'id="%s"[^>]*text="\{s:v\}"' % re.escape(i), xml)): prob.append('%s must be a Label with text="{s:v}"' % i)
        for c in e['classes']:
            if c not in cls_css: prob.append('%s: class %s has no css rule' % (i, c))
    return prob, con


def number_problems(css, src=None):
    """the placement classes .q1, .q2 .. are numbered in the order of the layout, so a new panel shifts them: each has its one rule from pin(),
    and nothing (no other rule, no line of this generator) may name one. Otherwise the rule lands on another panel without an error"""
    bare = re.sub(r'/\*.*?\*/', '', css, flags=re.S); prob = []; seen = {}
    for sel in re.findall(r'(?:^|[}])\s*([^{}@]+)\{', bare):
        for part in sel.split(','):
            for q in re.findall(r'\.q\d+', part):
                if part.strip() != q or ',' in sel: prob.append('css rule on a numbered class: ' + sel.strip())
                elif q in seen: prob.append('two css rules for ' + q)
                else: seen[q] = 1
    for f in (src or [os.path.abspath(__file__), hud_art.__file__]):
        for i, l in enumerate(open(f, encoding='utf-8'), 1):
            if re.search(r'\.q[1-9]\d*\b', l) and 'placement classes' not in l: prob.append('%s:%d names a numbered class' % (os.path.basename(f), i))
    return prob


def text_groups(xml, text_ids, ids):
    """(PT9 / perf B2) every top-level panel with a "show" class (an id directly under the screen with class Box) -> the text ids of
    its descendants. Only boxes the contract lists, only text ids; a box with no texts is left out."""
    import xml.etree.ElementTree as ET
    try: root = ET.fromstring(re.sub(r'<\?xml[^>]*>', '', xml))
    except ET.ParseError: return {}
    out = {}
    for el in root.iter():
        i = el.get('id')
        if not i or i not in ids or 'Box' not in (el.get('class') or '').split(): continue
        kids = sorted(k.get('id') for k in el.iter() if k is not el and k.get('id') in text_ids)
        if kids: out[i] = kids
    # a text inside two boxes (nested boxes) follows the innermost one only
    seen = {}
    for g, kids in sorted(out.items(), key=lambda kv: len(kv[1])):
        for k in kids: seen.setdefault(k, g)
    return {g: [k for k in kids if seen[k] == g] for g, kids in out.items() if any(seen[k] == g for k in kids)}


def write_hud_json(con, n_ids, xml_text=None):
    p = os.path.join(HERE, '..', 'out', 'hud.json')
    old = json.load(open(p)) if os.path.exists(p) else {}
    data = {k: v for k, v in old.items() if k == 'apache'}            # keep what another tool put there for the script
    data.update(board_steps=BOARD_STEPS, board_ext=BOARD_EXT, board_px=BOARD_PX, board_step_px=STEP, cep_step=CEP_STEP, cep_n=CEP_N,
                needle_steps=72, needle_deg=5, heading_steps=72, pitch_steps=21, pitch_deg_per_step=2, pitch_level=10,
                hold_steps=21, ticket_steps=21, cap_steps=11, hp_steps=21, heat_steps=11, seats=6, missions=5, flashes=4, impacts=3,
                sight=dict(SIGHT), hmd=dict(pitch=HMD_PITCH, roll_steps=HMD_ROLL_STEPS, ppd=round(HMD_PPD, 4), bar_steps=20, vsi_steps=21, slip_steps=21),
                help_lines=5, end_rows=5, panel_ids=n_ids, layout=NAME)
    text_px('')      # the message font's widths, space to ~, 1/1000 em (70_hud.js msgFit)
    data['adv'] = [ADV[chr(c)] for c in range(32, 127)]
    data['msg'] = dict(font=MSG_FONT, ls=MSG_LS, mv_prompt=[w - 2 * MSG_PAD for w in PROMPT_W], mv_toast=[w - 2 * TOAST_PAD for w in TOAST_W])
    if con:
        script = contract(o2=False) or {}
        held = sorted(i for i in con if i not in script)              # overhaul 2 rows SCRIPT.md does not list yet (o2_rows())
        con = {i: e for i, e in con.items() if i in script}
        data['ids_pending'] = held
        data['ids'] = sorted(con)
        data['text_ids'] = sorted(i for i, e in con.items() if e['text'])
        data['swap_counts'] = {i: [len(g) for g in e['swaps']] for i, e in con.items() if e['swaps']}
        data['words'] = {'mv_an_title': [hud_art.slug(t) for t, _ in hud_art.words(FLAGS, SECOND_LABELS)], 'mv_end_title': [hud_art.slug(t) for t, _ in hud_art.ENDS]}      # 70_hud.js hudTitle
        data['button_ids'] = sorted(i for i, e in con.items() if e.get('button'))
        # (PT9 / perf B2) top-level box -> the text ids inside it: the script sends a hidden box's texts as "" (10_util HUD_GROUP)
        if xml_text: data['groups'] = text_groups(xml_text, set(data['text_ids']), set(con))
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
    # the second helicopter's titles are pictures: one for every airframe of 00_config.js
    have = set(re.findall(r'\blabel: "([^"]+)", HEALTH:', open(os.path.join(HERE, '..', 'src', '00_config.js'), encoding='utf-8').read()))
    if have != set(SECOND_LABELS): prob.append('SECOND_LABELS %s, 00_config.js has the airframes %s' % (sorted(SECOND_LABELS), sorted(have)))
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
def classes(rifle, snipe, own, pilot):
    """the class card's lines as src/20_players.js classLine writes them; own = the reader's line"""
    L = ['INFANTRY  %s  HOLD E  FIRE MISSION (5 KILLS)' % rifle, 'SNIPER  %s  HOLD E  RECON RUN (3 KILLS)  3/5' % snipe, 'SUPPORT  M249  HOLD E  AMMO CRATE  4/4', 'MEDIC  MP5-SD  HOLD E  HEALTH BOX  2/4', 'PILOT  FIVE-SEVEN  %s' % pilot]
    return {'mv_cls_l%d' % (i + 1): {'text': ('> ' if i + 1 == own else '   ') + t} for i, t in enumerate(L)}


def states():
    S = SIGHT
    gx = lambda px_: 'x%d' % (int(round(px_ / float(S['STEP']))) + S['NX'])
    gy = lambda py_: 'y%d' % (int(round(py_ / float(S['STEP']))) + S['NY'])
    obj = {'mv_obj': {'add': ['show', 'me_ct']}, 'mv_tk_t': {'text': '312'}, 'mv_tk_ct': {'text': '287', 'add': ['bleed']},
           'mv_phase': {'text': 'BATTLE', 'add': ['ph_battle']}, 'mv_clock': {'text': '14:32'},
           'mv_tkbar_t': {'add': ['w16']}, 'mv_tkbar_ct': {'add': ['w14']},
           'mv_flag_a': {'add': ['own_t', 'cap0']}, 'mv_flag_b': {'add': ['own_n', 'cap6', 'capt_ct']}, 'mv_flag_c': {'add': ['own_t', 'cap0']},
           'mv_flag_d': {'add': ['own_ct', 'cap3', 'capt_t', 'defend']}, 'mv_flag_e': {'add': ['own_ct', 'cap0']},
           'mv_fst_b': {'text': 'CAPTURING'}, 'mv_fst_d': {'text': 'DEFENDING'},
           'mv_fst_e': {'text': 'REVERTING'}}
    pilot = dict(obj, **{
        'mv_fly': {'add': ['show', 'seat_pilot']}, 'mv_hdg': {'add': ['h9']}, 'mv_hdg_txt': {'text': '045'},
        'mv_hm_roll': {'add': ['x72']}, 'mv_hm_bank': {'add': ['x77']}, 'mv_hm_pitch': {'add': ['y41']}, 'mv_hm_ias': {'text': '118'}, 'mv_hm_alt': {'text': '42'},
        'mv_hm_vs': {'text': '+2.4 M/S'}, 'mv_hm_vsi': {'add': ['p12']}, 'mv_hm_tq': {'add': ['w14']}, 'mv_hm_tq_txt': {'text': '86'},
        'mv_hm_nr': {'add': ['w17']}, 'mv_hm_nr_txt': {'text': '99'}, 'mv_hm_coll': {'add': ['w11']}, 'mv_hm_slip': {'add': ['p12']},
        'mv_hm_hold': {}, 'mv_hm_view': {'add': ['v_cockpit']}, 'mv_hm_hp': {'add': ['hp14']}, 'mv_hm_wpn': {'text': 'RKT 4   GUN 400   MSL 4'},
        'mv_hm_warn1': {'add': ['on'], 'text': 'LOW RPM'}, 'mv_hm_warn2': {'add': ['on'], 'text': 'PULL UP'},
        'mv_seat_1': {'text': 'PILOT    skink52', 'add': ['me']}, 'mv_seat_2': {'text': 'GUNNER   Bot Wesley'}, 'mv_seat_3': {'text': 'WING L   -'},
        'mv_seat_4': {'text': 'WING R   Maru'}, 'mv_seat_5': {'text': 'GUNNER  Lieutenant Com..'}, 'mv_fly_info': {'text': ''},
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
    st = {
        'lobby': {'_chat_top': 800,
                  'mv_obj': {'add': ['show', 'me_ct']}, 'mv_tk_t': {'text': '500'}, 'mv_tk_ct': {'text': '500'}, 'mv_tkbar_t': {'add': ['w20']}, 'mv_tkbar_ct': {'add': ['w20']},
                  'mv_phase': {'text': 'PREPARE', 'add': ['ph_prep']}, 'mv_clock': {'text': '0:12'},
                  'mv_flag_a': {'add': ['own_t']}, 'mv_flag_b': {'add': ['own_n']}, 'mv_flag_c': {'add': ['own_n']}, 'mv_flag_d': {'add': ['own_n']}, 'mv_flag_e': {'add': ['own_ct']},
                  'mv_brief': {'add': ['show']}, 'mv_brief_role': {'text': 'SUPPORT'}, 'mv_brief_l1': {'text': 'M249'},
                  'mv_brief_l2': {'text': 'MOUSE1 / MOUSE2  CLASS'},
                  'mv_brief_spawn': {'text': 'R  DEPLOY: E CRASH SITE'}, 'mv_brief_count': {'text': 'ASSAULT IN 12'},
                  'mv_feed_1': {'text': ''}},
        # overhaul 4 (playtest of mv-1.0.1: "the ROUND 1 HUD overlays the role information"): the round's first seconds in the briefing
        # room, every panel that can show at once; nothing may overlap at 4:3, 16:10, 16:9 or 21:9 (hud_check "_no_overlap")
        'round_start': {'_extends': 'lobby', '_chat_top': 600,
                        'mv_announce': {'add': ['show', 'an_neutral', 'bd_n', 'pop1']}, 'mv_an_title': {'text': 'ROUND 1'}, 'mv_an_sub': {'text': 'PAVN 0  :  US 0'},
                        'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'SNIPER IS FULL'},
                        'mv_cls': {'add': ['show', 'hl3']}, 'mv_cls_title': {'text': 'CLASS: SUPPORT'}, **classes('FAMAS', 'SSG 08', 3, 'NEEDS A FLAG'),
                        'mv_cls_foot': {'text': 'CLICK  CLASS / DEPLOY POINT'}, 'mv_brief_l2': {'text': ''}, 'mv_brief_spawn': {'text': 'CLICK  DEPLOY: E CRASH SITE'},
                        'mv_help': {'add': ['show']}, 'mv_help_title': {'text': 'COMMANDS  1/3'}, 'mv_help_l1': {'text': '!spawn a-e | base | heli'},
                        '_no_overlap': [['mv_cls', 'mv_prompt'], ['mv_announce', 'mv_brief'], ['mv_announce', 'mv_toast'], ['mv_brief', 'mv_toast'], ['mv_brief', 'mv_cls'],
                                        ['mv_brief', 'mv_help'], ['mv_brief', 'mv_info'], ['mv_announce', 'mv_help'], ['mv_toast', 'mv_cls'],
                                        ['mv_announce', 'mv_status'], ['mv_brief', 'mv_obj'], ['mv_announce', 'mv_obj'], ['mv_brief', 'mv_feed_1']],
                        '_max_words': {'mv_an_sub': 8, 'mv_toast_text': 5, 'mv_brief_role': 3, 'mv_brief_l2': 4}},
        'deploy': dict(obj, **{
            'mv_announce': {'add': ['show', 'an_neutral', 'bd_ct', 'pop2']}, 'mv_an_title': {'text': 'ASSAULT BEGINS'}, 'mv_an_sub': {'text': 'HOLD 3 FLAGS: PAVN BLEEDS'},
            'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'SUPPORT  12 PTS'},
            'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'HOLD E  ARMORY'},
            'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'REPAIRING'}, 'mv_hold_bar': {'add': ['p8']},
            'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'PILOT: AT YOUR PAD'},
            'mv_feed_1': {'add': ['show', 'feed_good'], 'text': 'We took B BRIDGE'},
            '_no_overlap': [['mv_announce', 'mv_status'], ['mv_announce', 'mv_hold'], ['mv_announce', 'mv_prompt'], ['mv_announce', 'mv_toast'],
                            ['mv_hold', 'mv_prompt'], ['mv_prompt', 'mv_toast'], ['mv_status', 'mv_feed_1'], ['mv_announce', 'mv_obj']],
            '_max_words': {'mv_an_sub': 8, 'mv_toast_text': 7, 'mv_prompt_text': 4, 'mv_hold_text': 2, 'mv_st_role': 5}}),
        'infantry': dict(obj, **{
            'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  MAN GUN'},
            'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'MISSION SENT'},
            '_max_words': {'mv_prompt_text': 4, 'mv_hold_text': 2, 'mv_toast_text': 7, 'mv_st_role': 5},
            'mv_feed_1': {'add': ['show', 'feed_good'], 'text': 'We took B BRIDGE'},
            'mv_feed_2': {'add': ['show', 'feed_bad'], 'text': 'Our howitzer 2 knocked out'},
            'mv_feed_3': {'add': ['show'], 'text': 'p12 shot down a Mi-8TV'}}),
        'capture': dict(obj, **{'mv_flag_c': {'add': ['own_t', 'cap6', 'capt_ct', 'here']}, 'mv_fst_c': {'text': 'CAPTURING'},
                                'mv_announce': {'add': ['show', 'an_good', 'bd_ct', 'pop1']}, 'mv_an_title': {'text': 'CRASH SITE CAPTURED'},
                                'mv_an_sub': {'text': 'US 3  :  PAVN 2 FLAGS'},
                                'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'INFANTRY  16 PTS'}, 'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'CAPTURING 58%  x2'},
                                'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'UPGRADE READY'}}),
        # as many men of both sides at a neutral flag: CONTESTED on the strip, the big ring and in the prompt
        'contested': dict(obj, **{'mv_flag_b': {'add': ['own_n', 'cap4', 'capt_ct', 'here', 'contest']}, 'mv_fst_b': {'text': 'CONTESTED'},
                                  'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'CONTESTED'}}),
        # the line skink52 named: a man at his own quiet flag, all the time he stands there
        'holding': dict(obj, **{'mv_flag_c': {'add': ['own_ct', 'cap0', 'here']}, 'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'HOLDING C'}}),
        # HOLD E, the one ability key on foot (classes lane): the bar, and what follows it
        'hold_e_medic': dict(obj, **{'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'MEDIC  9 PTS'}, 'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'HEALTH BOX'}, 'mv_hold_bar': {'add': ['p12']},
                                     'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'HOLD E  HEALTH BOX'}}),
        'recon': dict(obj, **{'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'RECON RUN'}, 'mv_hold_bar': {'add': ['p16']}, 'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': '14 ENEMIES ON RADAR'},
                              'mv_feed_1': {'add': ['show', 'feed_good'], 'text': 'Recon: 14 enemies on the radar'}}),
        # the longest texts of each message line
        'long_texts': dict(obj, **{'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'INFANTRY  120 PTS'}, 'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  BUY AN-M14 INCENDIARY'},
                                   'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'AN-M14 INCENDIARY: NOT SOLD HERE'}, 'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'FIRE MISSION'}, 'mv_hold_bar': {'add': ['p20']},
                                   'mv_feed_1': {'add': ['show', 'feed_bad'], 'text': 'We lost a Mi-8TV to Lieutenant Commando'}}),
        # men of both sides at a flag that is one side's, which has as many or more: DEFENDING on the strip and the ring for both; the prompt says it to the owner's man only
        'defending': dict(obj, **{'mv_flag_e': {'add': ['own_ct', 'cap4', 'capt_t', 'here', 'defend']}, 'mv_fst_e': {'text': 'DEFENDING'},
                                  'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'DEFENDING E'}}),
        'defended_attacker': dict(obj, **{'mv_obj': {'add': ['show', 'me_t']}, 'mv_flag_e': {'add': ['own_ct', 'cap4', 'capt_t', 'here', 'defend']}, 'mv_fst_e': {'text': 'DEFENDING'},
                                          'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'CONTESTED'}}),
        'under_attack': dict(obj, **{'mv_announce': {'add': ['show', 'an_warn', 'bd_n', 'pop2']}, 'mv_an_title': {'text': 'CRASH SITE UNDER ATTACK'}, 'mv_an_sub': {'text': 'PAVN AT THE FLAG'}}),
        'final_minute': dict(obj, **{'mv_clock': {'text': '0:58'}, 'mv_tk_t': {'text': '61', 'add': ['bleed']}, 'mv_tkbar_t': {'add': ['w3']}, 'mv_tk_ct': {'text': '48'}, 'mv_tkbar_ct': {'add': ['w2']},
                                     'mv_announce': {'add': ['show', 'an_warn', 'bd_n', 'pop1']}, 'mv_an_title': {'text': 'FINAL MINUTE'}, 'mv_an_sub': {'text': 'PAVN 61  :  US 48 TICKETS'},
                                     'mv_feed_1': {'add': ['show', 'feed_bad'], 'text': 'Our tickets: 50'}}),
        'second_heli': dict(obj, **{'mv_announce': {'add': ['show', 'an_neutral', 'bd_n', 'pop1']}, 'mv_an_title': {'text': 'SECOND Mi-8TV READY'}, 'mv_an_sub': {'text': 'ON YOUR PAD'},
                                    'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'PILOT  2 PTS'}, 'mv_feed_1': {'add': ['show', 'feed_good'], 'text': 'Second Mi-8TV on our pad'}}),
        # a title nobody has drawn yet: the live label takes over (_live: not turned into a picture below)
        'live_title': dict(obj, **{'_live': 1, 'mv_announce': {'add': ['show', 'an_neutral', 'bd_t', 'pop1']}, 'mv_an_title': {'text': 'PAVN TOOK CRASH SITE'}, 'mv_an_sub': {'text': 'PAVN 3  :  US 2 FLAGS'}}),
        'roles': dict(obj, **{'mv_info': {'add': ['show']}, 'mv_info_title': {'text': 'CLASSES'}, 'mv_info_l1': {'text': 'PILOTS 3/3: !class pilot OR !air'}, 'mv_info_l2': {'text': 'GUN: E'},
                              'mv_info_l3': {'text': 'HELICOPTER: E'}, 'mv_info_l4': {'text': '!spawn a-e | base | heli'}, 'mv_info_foot': {'text': ''}}),
        # the armory at a rack, only with the server's plugin: five lines, and the tall plate (the US side's longest list has 7, room for one more); then away from a rack (CLASS 25_weapons.js armoryLines, drawArmory)
        'armory': dict(obj, **{'mv_info': {'add': ['show', 'hl2']}, 'mv_info_title': {'text': 'ARMORY   16 POINTS'}, 'mv_info_l1': {'text': '   M4A4   15'}, 'mv_info_l2': {'text': '> M4A1-S   15'},
                               'mv_info_l3': {'text': '   PILOT SEAT   18'}, 'mv_info_l4': {'text': '   AWP   21'}, 'mv_info_l5': {'text': '   M18 SMOKE   5'}, 'mv_info_foot': {'text': 'E  NEXT   HOLD E  BUY'},
                               'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'INFANTRY  16 PTS'}, 'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  BUY M4A1-S'}}),
        'armory_8': {'_extends': 'armory', 'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'INFANTRY  120 PTS'}, 'mv_info': {'add': ['show', 'tall', 'hl6'], 'remove': ['hl2']}, 'mv_info_title': {'text': 'ARMORY   120 POINTS'}, 'mv_info_l1': {'text': '   M4A4   OWNED'}, 'mv_info_l2': {'text': '   M4A1-S   IN HAND'},
                     'mv_info_l5': {'text': '   M18 SMOKE   5'}, 'mv_info_l6': {'text': '> AN-M14 INCENDIARY   8'}, 'mv_info_l7': {'text': '   M26 FRAG   6'}, 'mv_info_l8': {'text': '   ONE MORE LINE   9'},
                     'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  BUY AN-M14 INCENDIARY'}},
        'armory_field': {'_extends': 'armory_8', 'mv_info': {'add': ['show', 'tall'], 'remove': ['hl6']}, 'mv_info_l6': {'text': '   AN-M14 INCENDIARY   8'}, 'mv_info_foot': {'text': 'AT A RACK   !smoke  !fire  !frag'},
                         'mv_prompt': {'remove': ['show']}, 'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'SMOKE: NOT SOLD HERE'}},
        # the same rack without a plugin: no points, no prices, no armory key
        'rack_no_plugin': dict(obj, **{'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  MACHINE GUNNER'}}),
        'fire_mission': dict(obj, **{'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': 'HOLD E  FIRE MISSION'},
                                     'mv_hold': {'add': ['show']}, 'mv_hold_text': {'text': 'FIRE MISSION'}, 'mv_hold_bar': {'add': ['p13']}}),
        # dead: the strip and the feed stay
        'death': dict(obj, **{'mv_feed_1': {'add': ['show', 'feed_bad'], 'text': 'We lost B BRIDGE'}}),
        # (overhaul 6 integration, C16) page 2 of src/90_main.js HELP_PAGES as the game writes it (the four S3 classes, the S2 armory)
        'help': dict(obj, **{'mv_help': {'add': ['show']}, 'mv_help_title': {'text': 'COMMANDS 2/3'},
                             'mv_help_l1': {'text': 'PILOT: CAPTURE A FLAG FIRST'}, 'mv_help_l2': {'text': '!rifle !mg !sniper: KIT'},
                             'mv_help_l3': {'text': 'HOLD E: YOUR CLASS ABILITY'}, 'mv_help_l4': {'text': ''},
                             'mv_help_l5': {'text': ''}, 'mv_help_foot': {'text': ''},
                             'mv_xhair': {'add': ['xh_show']}}),
        'fly_pilot': pilot,
        'fly_pilot_2': pilot2,
        # overhaul 2: the class popup, the aid indicator both ways, the missile seeker and lock (on screen and as an edge arrow).
        # (overhaul 6 integration, C16) the class menu as S3's src/20_players.js classLine writes it: the four classes (INFANTRY,
        # SNIPER, SUPPORT, PILOT), one line each, weapon + ability + count / limit or the PILOT's price; lines 5-6 stay empty. The
        # longest real lines: the US PILOT's ("NO HELI" is 7 characters like "12 PTS" + 1) and the SNIPER's with the AWP.
        'class_list': dict(obj, **{
            'mv_toast': {'add': ['show']}, 'mv_toast_text': {'text': '+ MEDI-SHOT'},
            'mv_cls': {'add': ['show', 'hl3']}, 'mv_cls_title': {'text': 'SUPPORT IS FULL (4)'}, **classes('M4A1-S', 'AWP', 3, 'NO HELI'), 'mv_cls_l6': {'text': ''},
            'mv_cls_foot': {'text': 'MOUSE1 / MOUSE2  CLASS'}}),
        'class_card': dict(obj, **{
            'mv_status': {'add': ['show']}, 'mv_st_role': {'text': 'SNIPER  8 PTS'},
            'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'MEDI-SHOT 42 S'},
            'mv_cls': {'add': ['show', 'hl2']}, 'mv_cls_title': {'text': 'CLASS: SNIPER'}, **classes('GALIL AR', 'SSG 08', 2, '18 PTS'), 'mv_cls_l6': {'text': ''},
            'mv_cls_foot': {'text': '!class <name>: NEXT DEPLOY'}}),
        'fly_missile': dict(pilot, **{'mv_msl': {'add': ['show', 'ms_seek']}, 'mv_msl_txt': {'text': 'MSL  SEEKING'},
                                      'mv_pmsl': {'add': ['on', gx(-84)]}, 'mv_pmsly': {'add': [gy(-36)]}, 'mv_pmsla': {'add': ['ms_seek']},
                                      'mv_hm_wpn': {'text': 'BRG 16   GUN 400   MSL 2'}}),
        'fly_missile_lock': dict(pilot, **{'mv_msl': {'add': ['show', 'ms_lock']}, 'mv_msl_txt': {'text': 'MOUSE1  MISSILE'},
                                           'mv_pmsl': {'add': ['on', gx(120)]}, 'mv_pmsly': {'add': [gy(-96)]}, 'mv_pmsla': {'add': ['ms_lock']},
                                           'mv_prkt': {'add': ['on', gx(-S['EDGE_X'])]}, 'mv_prkty': {'add': [gy(-24)]}, 'mv_prkta': {'add': ['edge', 'd4']},
                                           'mv_hm_wpn': {'text': 'MSL 1   GUN 320'}}),
        'fly_missile_edge': dict(pilot2, **{'mv_msl': {'add': ['show', 'ms_lock']}, 'mv_msl_txt': {'text': 'MOUSE1  MISSILE'},
                                            'mv_pmsl': {'add': ['on', gx(S['EDGE_X'])]}, 'mv_pmsly': {'add': [gy(120)]}, 'mv_pmsla': {'add': ['ms_lock', 'edge', 'd1']}}),
        'fly_gunner': dict(obj, **{
            'mv_fly': {'add': ['show', 'seat_gunner']}, 'mv_ai_roll': {'add': ['x34']}, 'mv_ai_pitch': {'add': ['pit12']}, 'mv_n_alt': {'add': ['a9']},
            'mv_hdg': {'add': ['h40']}, 'mv_hdg_txt': {'text': '200'}, 'mv_alt_txt': {'text': '45'}, 'mv_heli_hp': {'add': ['hp17']},
            'mv_seat_1': {'text': 'PILOT    Bot Kyle'}, 'mv_seat_2': {'text': 'GUNNER   skink52', 'add': ['me']}, 'mv_seat_3': {'text': 'RIDER    -'},
            'mv_gun': {'add': ['show']}, 'mv_gun_name': {'text': 'PK DOOR GUN'}, 'mv_gun_ammo': {'text': 'BELT 87'}, 'mv_gun_heat': {'add': ['ht6']},
            'mv_xhair': {'add': ['xh_show']}, 'mv_pgun': {'add': ['on', gx(-30)]}, 'mv_pguny': {'add': [gy(18)]},
            'mv_feed_1': {'add': ['show', 'feed_bad'], 'text': 'C VILLAGE under attack'}}),
        'mounted_hot': dict(obj, **{'mv_gun': {'add': ['show', 'hot']}, 'mv_gun_name': {'text': 'M2 .50 CAL'}, 'mv_gun_ammo': {'text': 'RELOADING 3 s'},
                                    'mv_gun_heat': {'add': ['ht10']}, 'mv_xhair': {'add': ['xh_hot']},
                                    'mv_pgun': {'add': ['on', gx(12)], }, 'mv_pguny': {'add': [gy(24)]}, 'mv_pguna': {'add': ['far']},
                                    'mv_prompt': {'add': ['show']}, 'mv_prompt_text': {'text': 'E  LEAVE'}}),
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
            'mv_b_shell': {'text': 'SMOKE'}, 'mv_b_state': {'text': ''},
            'mv_b_msn': {'text': 'MISSION 1/3'}, 'mv_b_stats': {'text': ''},
            '_max_words': {'mv_b_gun': 4, 'mv_b_shell': 2, 'mv_b_range': 2, 'mv_b_msn': 2}}),
        'end': dict(obj, **{
            '_chat_top': 800, 'mv_tk_t': {'text': '0'}, 'mv_tkbar_t': {'add': ['w0']}, 'mv_tk_ct': {'text': '212'}, 'mv_tkbar_ct': {'add': ['w8']}, 'mv_flag_a': {'add': ['own_ct', 'cap0']}, 'mv_flag_b': {'add': ['own_ct', 'cap0']}, 'mv_flag_d': {'add': ['own_ct', 'cap0']}, 'mv_fst_b': {}, 'mv_fst_d': {}, 'mv_fst_e': {},
            'mv_phase': {'text': 'ROUND OVER', 'add': ['ph_end']}, 'mv_clock': {'text': '0:09'},
            'mv_end': {'add': ['show', 'win_ct', 'res_win']}, 'mv_end_title': {'text': 'VICTORY'}, 'mv_end_sub': {'text': 'US FORCES HOLD THE VALLEY'},
            'mv_end_tk_t': {'text': '0'}, 'mv_end_fl_t': {'text': '1'}, 'mv_end_tk_ct': {'text': '212'}, 'mv_end_fl_ct': {'text': '4'},
            'mv_end_n1': {'text': '1.  skink52', 'add': ['tm_ct']}, 'mv_end_k1': {'text': '24'}, 'mv_end_c1': {'text': '5'},
            'mv_end_n2': {'text': '2.  Maru', 'add': ['tm_t']}, 'mv_end_k2': {'text': '19'}, 'mv_end_c2': {'text': '2'},
            'mv_end_n3': {'text': '3.  Bot Wesley', 'add': ['tm_ct']}, 'mv_end_k3': {'text': '15'}, 'mv_end_c3': {'text': '3'},
            'mv_end_foot': {'text': 'YOU  24 KILLS  5 CAPS     NEXT ROUND IN 9'}}),
    }
    st['end_defeat'] = dict(st['end'], **{'mv_end': {'add': ['show', 'win_t', 'res_lose']}, 'mv_end_title': {'text': 'DEFEAT'}, 'mv_end_sub': {'text': 'THE PAVN HOLDS THE VALLEY'}, 'mv_tk_t': {'text': '187'}, 'mv_tk_ct': {'text': '0'}, 'mv_tkbar_t': {'add': ['w7']}, 'mv_tkbar_ct': {'add': ['w0']},
                            **{'mv_flag_' + l: {'add': ['own_ct' if l == 'e' else 'own_t', 'cap0']} for l, _ in FLAGS}, 'mv_end_tk_t': {'text': '187'}, 'mv_end_tk_ct': {'text': '0'}, 'mv_end_fl_t': {'text': '4'}, 'mv_end_fl_ct': {'text': '1'}})
    # as 70_hud.js hudTitle: a title with a picture lights the picture and leaves the live label empty
    for v in st.values():
        for lab_, panel, words in (('mv_an_title', 'mv_an_word', hud_art.words(FLAGS, SECOND_LABELS)), ('mv_end_title', 'mv_end_word', hud_art.ENDS)):
            n = hud_art.slug((v.get(lab_) or {}).get('text') or '')
            if n and '_live' not in v and n in [hud_art.slug(t) for t, _ in words]: v[lab_] = {'text': ''}; v[panel] = {'add': ['w_' + n]}
    for n, v in st.items():
        v.pop('_live', None)
        # as 70_hud.js msgFit: the plate the text fits
        for p_ in ('mv_prompt', 'mv_toast'):
            t = (v.get(p_ + '_text') or {}).get('text') or ''
            if t: v[p_] = dict(v.get(p_) or {}, add=[c for c in (v.get(p_) or {}).get('add', []) if not re.match(r'w\d$', c)] + ['w%d' % msg_step(t, p_ == 'mv_prompt')])
        # on foot, alive, no card asked for: nothing round the crosshair. (The briefing room's card, the board, the helmet sight and the win screen are the screen)
        if n not in ('lobby', 'round_start', 'board', 'end', 'end_defeat') and not n.startswith('fly_pilot') and not n.startswith('fly_missile'): v['_clear_centre'] = CENTRE
    return {k: split(v) for k, v in st.items()}


def split(state):
    """a state's marks as the script sends them (70_hud.js hStep): one step number becomes the outer panel's and the inner one's"""
    if not isinstance(state, dict): return state
    out = {i: dict(e) if isinstance(e, dict) else e for i, e in state.items()}
    for i, e in state.items():
        if i not in STEP2 or not e.get('add'): continue
        fid, ch, n = STEP2[i]; keep = []
        for c in e['add']:
            m = re.match('^%s([0-9]+)$' % ch, c)
            if m: k = int(m.group(1)); keep.append('%s%d' % (ch, k // n)); out[fid] = {'add': ['%s%d' % (ch, k % n)]}
            else: keep.append(c)
        out[i] = dict(e, add=keep)
    return out


def fly_preview(D, path, roll=15, pitch=-6, alt=132, hdg=45, hp=6):
    """the instrument cluster drawn the way Panorama will (needle and horizon rotations, the class-picked frames): hud_check.py
    does not rotate, so this is the picture to judge the gauges by. pitch in degrees, nose up positive (pit = 10 + pitch / 2)."""
    L = lambda n: Image.open(os.path.join(D, n + '.png')).convert('RGBA')
    k = 2; W, H = DASH_W * k, (DASH_H + 110) * k; F = GD / float(G)
    yy = np.linspace(0, 1, H)[:, None, None]
    bg = np.array([120, 150, 150]) * (1 - yy) + np.array([52, 70, 40]) * yy
    im = Image.fromarray(np.dstack([np.repeat(bg, W, 1), np.full((H, W), 255)]).astype(np.uint8), 'RGBA')
    oy = 110 * k
    im.alpha_composite(L('dash'), (0, oy))
    im.alpha_composite(L('hp_%d' % max(0, min(20, hp))).resize((HPW * k, 10 * k), Image.LANCZOS), (HPX * k, oy + HPY * k))
    if hp < 10: im.alpha_composite(L('rtb_on').resize((54 * k, 22 * k), Image.LANCZOS), (RTBX * k, oy + RTBY * k))

    def put(layer, i): im.alpha_composite(layer.resize((GD * k, GD * k), Image.LANCZOS), (GX[i] * k, oy + GY * k))
    put(L('g_alt'), 1); put(L('g_needle').rotate(-(alt % 100) * 3.6, resample=Image.BICUBIC), 1); put(L('g_bezel'), 1)
    pit = max(0, min(20, int(round(10 + pitch / 2.0))))
    ball = L('ai_%d' % pit).resize((G * k, G * k), Image.LANCZOS)
    ball.alpha_composite(L('ai_ptr').resize((G * k, G * k), Image.LANCZOS))
    put(ball.rotate(-roll, resample=Image.BICUBIC), 0); put(L('g_bezel_ai'), 0)
    tz = lambda v: int(round(v * TZ)) * k; tx = (W - tz(TAPE_WIN + 24)) // 2
    im.alpha_composite(L('tape_%d' % (int(round(hdg / 5.0)) % 72)).resize((tz(TAPE_WIN), tz(TAPE_H)), Image.LANCZOS), (tx + tz(12), tz(12))); im.alpha_composite(L('tape_frame').resize((tz(TAPE_WIN + 24), tz(86)), Image.LANCZOS), (tx, 0))
    d = ImageDraw.Draw(im)
    d.text((W / 2, tz(TAPE_H + 34)), '%03d' % hdg, font=font(16 * k), fill=AMBER + (255,), anchor='mm')
    d.text(((GX[1] + GD / 2) * k, oy + (GY + GD / 2 - 24 * F) * k), str(alt), font=font(14 * k), fill=PHOS + (255,), anchor='mm')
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
    at('hm_slip', C2 - 85, 775, 170, 30); at('hm_ball', C2 - 85 + 74 + (max(0, min(20, int(round(slip)) + 10)) - 10) * 6, 779, 22, 22)
    at('hm_hold_on' if hold else 'hm_hold_off', C2 + 192, 778, 120, 24); at('hm_v_' + view, C2 + 192, 750, 120, 24)
    at('hm_hpframe', C2 - 384, 808, 580, 28); at('hp_%d' % hp, C2 - 384 + 96, 815, 220, 14); txt(C2 - 384 + 336, 823, wpn, 17, 'lm')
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
    bad += prob + cfg_problems() + number_problems(css)
    for panel, words in (('mv_an_word', hud_art.words(FLAGS, SECOND_LABELS)), ('mv_end_word', hud_art.ENDS)):      # the contract names exactly the pictures there are
        want = ['w_' + hud_art.slug(t) for t, _ in words]
        if con and sorted(con[panel]['classes']) != sorted(want): bad.append('docs/SCRIPT.md: the row of %s must be: %s' % (panel, ', '.join(want)))
    # the strip hides CS2's round clock whole: nothing of its picture may be see-through there (24 Dec: at 90 % the count of the living shone through)
    a = np.asarray(Image.open(os.path.join(D, 'pl_obj.png')).convert('RGBA').getchannel('A')); q = a.shape[1] / float(OBJ_W); hx, hy = CS2_CLOCK
    a = a[:int(hy * q), int((OBJ_W / 2 - hx) * q):int((OBJ_W / 2 + hx) * q)]
    if OBJ_Y > 0 or a.min() < 255: bad.append('the objective strip does not hide CS2\'s round clock (y %d, thinnest alpha %d)' % (OBJ_Y, a.min()))
    words = script_words()
    for (fn, ln, call, n, lim, txt) in words: print('WORDS: src/%s:%d %s: %d words, at most %d: %s' % (fn, ln, call, n, lim, txt))
    if words and '--words-strict' in argv: bad.append('%d HUD strings over the R2 word limits (docs/OVERHAUL_4.md R2)' % len(words))
    hp = write_hud_json(con, n_ids, xml)
    pend = json.load(open(hp)).get('ids_pending') or []
    if pend: print('hud: NOTE %d overhaul-2 panel ids are built but held back from out/hud.json "ids" until docs/SCRIPT.md lists them '
                   '(copy the HUD-O2 table of docs/HUD.md into its HUD contract, then rerun): %s' % (len(pend), ' '.join(pend)))
    od = os.path.join(HERE, '..', 'out'); os.makedirs(os.path.join(od, 'hud'), exist_ok=True)
    sp = os.path.join(od, 'hud_states.json'); json.dump(states(), open(sp, 'w'), indent=1)
    fly_preview(D, os.path.join(od, 'hud', 'fly_preview_gunner.png'), roll=-10, pitch=4, alt=45, hdg=200, hp=17)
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
                              '--out', os.path.join(od, 'hud', 'hud'), '--text-fit', '--check-widths', '1440,1728,1920,2333', '--chat-note-below', '1900', '--covers', 'team-counter=mv_obj', '--label-font', 'Noto Sans JP=' + FONT_FILE])
    sys.exit(1 if (bad or rc) else 0)


if __name__ == '__main__':
    main(sys.argv[1:])
