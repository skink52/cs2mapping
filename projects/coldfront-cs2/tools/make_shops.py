"""AI-generated (Claude) for skink52. The trade of the town for mg_coldfront: sign boards, enamel plates, posters, price slates, shop window pictures, and the small models of a street of shops (28 Dec 2026).

    python tools/make_shops.py [all | sheets | models [names] | check | draw [names] [q=0]]

Three pictures of 2048: cf_shop_sign (painted boards and enamel, opaque), cf_shop_print (paper, chalk, goods, shop windows, opaque) and cf_shop_paint (lettering painted straight on plaster and brick, see-through).
Wood, iron, sacks and snow come from make_props.py's own sheets (cf_out_wood, _hard, _soft, _snow), so those cost nothing new.
Every name, brand, film and date is invented; German of December 1987. No red cross."""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); sys.path[:0] = [HERE]
import make_props as MP
from make_props import noise, step, rot
OUT = os.environ.get('COLDFRONT_SHOPS', 'F:/CS2Offload/coldfront_extras_20261229/shops'); ADD = OUT + '/addon'; REL = 'models/coldfront/shops'; N = 2048
FONTS = 'C:/Windows/Fonts/'
F = dict(fut='TCB_____.TTF', futl='TCM_____.TTF', futc='TCCB____.TTF', got='GOTHICB.TTF', black='OLDENGL.TTF', slab='ROCKB.TTF', slabx='ROCKEB.TTF', bod='BOD_B.TTF', bodp='BOD_PSTC.TTF', coop='COOPBL.TTF', brush='BRUSHSCI.TTF', gill='GILB____.TTF', gillc='GILC____.TTF', gillu='GILSANUB.TTF', hand='segoescb.ttf', chalk='segoeprb.ttf',
         type='courbd.ttf', book='SCHLBKB.TTF', bookr='CENSCBK.TTF', clar='BERNHC.TTF', goud='GOUDOSB.TTF', fork='FORTE.TTF', stencil='STENCIL.TTF', sans='arialbd.ttf', sansn='ARIALNB.TTF')
hexc = lambda c: tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
SS = 2                                                      # drawn twice as large


class Cell:
    """one picture in the making, drawn in the pixels of the sheet"""
    def __init__(self, w, h, base): self.w, self.h = w, h; self.im = Image.new('RGB', (w * SS, h * SS), hexc(base)); self.d = ImageDraw.Draw(self.im)

    def text(self, x, y, s, font, size, col, width=None, anchor='mm', track=0.0, shade=None, spin=0):
        """size = height of the font in pixels; width = the most it may take (it is made narrower, not smaller, down to 80 %)"""
        f = ImageFont.truetype(FONTS + F[font], int(size * SS)); tr = track * SS; L = sum(f.getlength(c) + tr for c in s) - tr if track else f.getlength(s); asc, desc = f.getmetrics(); im = Image.new('L', (int(L) + 40, asc + desc + 20), 0); d = ImageDraw.Draw(im)
        if track or '·' in s:                               # half of these typefaces have no middle dot: drawn by hand
            u = 20.0; e = d.textbbox((0, 0), 'x', font=f); r_ = size * SS * .075; m_ = 10 + (e[1] + e[3]) / 2
            for c in s:
                if c == '·': q = f.getlength('·'); d.ellipse([u + q / 2 - r_, m_ - r_, u + q / 2 + r_, m_ + r_], fill=255)
                else: d.text((u, 10), c, 255, f)
                u += f.getlength(c) + tr
        else: d.text((20, 10), s, 255, f)
        im = im.crop((14, 0, int(L) + 26, im.height)); b = d.textbbox((0, 0), 'HE', font=f); mid = 10 + (b[1] + b[3]) / 2; k = 1.0
        if width and im.width > width * SS: k = width * SS / im.width; q = max(k, .8); im = im.resize((int(im.width * k), int(im.height * k / q)), Image.LANCZOS); mid *= k / q
        if spin: im = im.rotate(spin, expand=True, resample=Image.BICUBIC); mid = im.height / 2
        X = x * SS - (0 if anchor[0] == 'l' else im.width if anchor[0] == 'r' else im.width / 2); Y = y * SS - mid
        if shade: self.im.paste(Image.new('RGB', im.size, hexc(shade[0])), (int(X + shade[1] * SS), int(Y + shade[1] * SS)), im)
        self.im.paste(Image.new('RGB', im.size, hexc(col)), (int(X), int(Y)), im); return im.width / SS

    def box(self, x0, y0, x1, y1, col, r=0, line=None, w=2): self.d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], r * SS, None if col is None else hexc(col), None if line is None else hexc(line), int(w * SS))
    def oval(self, x0, y0, x1, y1, col, line=None, w=2): self.d.ellipse([x0 * SS, y0 * SS, x1 * SS, y1 * SS], None if col is None else hexc(col), None if line is None else hexc(line), int(w * SS))
    def poly(self, p, col): self.d.polygon([(x * SS, y * SS) for x, y in p], hexc(col))
    def line(self, p, col, w=2): self.d.line([(x * SS, y * SS) for x, y in p], hexc(col), int(w * SS), joint='curve')
    def arr(self): return np.asarray(self.im.resize((self.w, self.h), Image.LANCZOS), 'f4') / 255


def wear(c, kind, seed, hard=1.0):
    """(colour, height, roughness) of a drawn picture after years in the weather"""
    h, w = c.shape[:2]; y, x = np.mgrid[:h, :w].astype('f4'); e = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)); n1, n2, n3 = noise(h, w, 40, seed), noise(h, w, 9, seed + 1, 3), noise(h, w, 150, seed + 2, 2); H = np.zeros((h, w), 'f4'); R = np.full((h, w), .62, 'f4')
    def over(a, col, t): return a * (1 - t[..., None]) + np.array(col, 'f4') * t[..., None]
    if kind == 'wood':
        g = noise(h, w, 7, seed + 3, 3, .55, 26.0); c = c * (.93 + .14 * g[..., None]); chip = step(.82, .88, n2 * .55 + n1 * .30 + g * .28) * hard; chip = np.maximum(chip, step(4, 1, e) * step(.5, .7, n2)); grey = (.36 + .16 * g)[..., None] * np.array((1.0, .95, .87), 'f4'); c = c * (1 - chip[..., None]) + grey * chip[..., None]
        streak = noise(h, w, 16, seed + 4, 3, .5, .10); c = over(c, (.20, .19, .17), np.clip(step(.52, .85, streak) * .30 * step(h * .1, h * .8, y) + .22 * step(9, 0, e), 0, .5)); H = -2.0 * chip + 1.1 * g; R = .55 + .25 * chip + .08 * n1
        c = c * .90 + c.mean(-1, keepdims=True) * .10 + .015
    elif kind == 'enamel':
        spot = step(.76, .85, n2 * .72 + n1 * .32); chip = np.maximum(step(.845, .88, n2 * .72 + n1 * .32) * hard, step(11, 2, e) * step(.55, .63, n2 * .6 + noise(h, w, 22, seed + 7, 2) * .45))
        for px, py in ((w * .5, 9), (w * .5, h - 9)) if h > w * .8 else ((9, h * .5), (w - 9, h * .5)):
            d = np.hypot(x - px, y - py) + 5 * (n2 - .5); chip = np.maximum(chip, step(9, 6, d)); c = over(c, (.42, .24, .12), .55 * step(20, 8, d)); c = over(c, (.42, .25, .14), .38 * step(3.2, .5, np.abs(x - px)) * step(0, 6, y - py) * step(60, 5, y - py))
        rust = np.stack([.24 + .20 * n2, .13 + .10 * n2, .08 + .05 * n2], -1); c = over(c, (.45, .27, .15), np.clip(noise(h, w, 5, seed + 9, 2) * spot * .5, 0, 1)); c = c * (1 - chip[..., None]) + rust * chip[..., None]; c = over(c, (.32, .30, .27), .12 * n3 + .14 * step(14, 0, e)); H = -2.4 * chip + 1.0 * step(0, 9, e); R = .22 + .60 * chip + .10 * n1
    elif kind == 'paper':
        c = c * np.array((.95, .92, .84), 'f4') * (.90 + .14 * n1[..., None]); c = over(c, (.42, .35, .25), .34 * step(.62, .85, n3 * .5 + n1 * .5) + .20 * step(10, 0, e) * n2); wr = np.abs(noise(h, w, 34, seed + 5, 3) - .5); c = c * (1 - .16 * step(.03, 0, wr)[..., None]); H = 1.2 * n1 + 1.6 * step(.05, 0, wr); R[:] = .90
        run = noise(h, w, 12, seed + 6, 3, .5, .12); c = over(c, (.55, .50, .42), .22 * step(.55, .8, run))
    elif kind == 'chalk': c = c * (.88 + .20 * n1[..., None]) + .05 * step(.45, .8, noise(h, w, 18, seed + 5, 3, .5, 4.0))[..., None]; H = .5 * n2; R[:] = .92
    elif kind == 'iron': chip = step(.66, .75, n2 * .6 + n1 * .4) * .8; c = over(c * (.80 + .4 * n2[..., None]), (.25, .14, .09), chip * .7); H = n2 * 1.4 - chip; R = .52 + .3 * chip
    elif kind == 'glass': c = c * (.92 + .10 * n3[..., None]); c = over(c, (.60, .62, .62), np.clip(.08 * step(.5, .9, n1) + .30 * step(26, 0, e) * n2 + .12 * step(h * .78, h, y), 0, 1)); R = .10 + .22 * step(.5, .9, n1) + .3 * step(20, 0, e)
    elif kind == 'plain': c = c * (.92 + .16 * n1[..., None]); H = n2 * .8; R[:] = .72
    return np.clip(c, 0.004, .96), H, np.clip(R, .06, .98)


# ================================================================ the sheets
SIGN, PRINT, PAINT = {}, {}, {}                             # name: (x, y, w, h, kind, function of a Cell, base colour)


def cell(D, name, x, y, w, h, kind, base):
    def take(f): D[name] = (x, y, w, h, kind, f, base); return f
    return take


def fascia(name, col, row, base, ink, words, font, size, line=None, sub=None, shade=None, icon=None, track=0.0):
    def f(c):
        W, H = c.w, c.h
        if line: c.box(7, 7, W - 7, H - 7, None, 3, line, 2.2)
        room = W - 60 - (2 * 86 if icon else 0)
        if sub: c.text(W / 2, H * .40, words, font, size, ink, room, track=track, shade=shade); c.text(W / 2, H * .80, sub, 'futc', 21, line or ink, room, track=1.5)
        else: c.text(W / 2, H * .5, words, font, size, ink, room, track=track, shade=shade)
        if icon: [icon(c, x, H / 2, 32, line or ink, base) for x in (58, W - 58)]
    SIGN[name] = (col * 1024 + 4, row * 100 + 4, 1016, 92, 'wood', f, base)


# ---- small drawings
def ic_pretzel(c, x, y, r, col, base):
    t = np.linspace(-2.45, 2.45, 60); P = [(x + r * 1.05 * math.sin(a) * (1.0 if abs(a) < 2.0 else 1 - (abs(a) - 2.0) * 1.1), y - r * .78 * math.cos(a) + r * .1) for a in t]; P = [(px, 2 * y - py) for px, py in P]; c.line(P, col, r * .26); a, b = P[0], P[-1]; c.line([a, (x + r * .42, y + r * .35)], col, r * .22); c.line([b, (x - r * .42, y + r * .35)], col, r * .22)
def ic_mortar(c, x, y, r, col, base): c.poly([(x - r * .75, y - r * .25), (x + r * .75, y - r * .25), (x + r * .45, y + r * .62), (x - r * .45, y + r * .62)], col); c.box(x - r * .62, y + r * .62, x + r * .62, y + r * .85, col); c.box(x - r * .9, y - r * .40, x + r * .9, y - r * .18, col, 2); c.line([(x - r * .05, y - r * .3), (x + r * .55, y - r * 1.0)], col, r * .22)
def ic_shoe(c, x, y, r, col, base): c.poly([(x - r * .35, y - r * .95), (x + r * .30, y - r * .95), (x + r * .28, y + r * .05), (x + r * .55, y + r * .30), (x + r * 1.05, y + r * .45), (x + r * 1.1, y + r * .70), (x - r * .45, y + r * .70)], col); c.box(x - r * .5, y + r * .72, x - r * .05, y + r * .95, col); c.box(x + r * .3, y + r * .72, x + r * 1.1, y + r * .84, col)
def ic_hat(c, x, y, r, col, base): c.oval(x - r * 1.1, y + r * .15, x + r * 1.1, y + r * .65, col); c.box(x - r * .6, y - r * .75, x + r * .6, y + r * .4, col, r * .25); c.box(x - r * .6, y + .02 * r, x + r * .6, y + r * .24, base)
def ic_anvil(c, x, y, r, col, base): c.poly([(x - r * 1.05, y - r * .45), (x + r * .9, y - r * .45), (x + r * .9, y - r * .1), (x + r * .3, y + r * .1), (x + r * .3, y + r * .4), (x + r * .65, y + r * .7), (x - r * .55, y + r * .7), (x - r * .2, y + r * .4), (x - r * .2, y + r * .1), (x - r * .55, y - r * .1)], col)
def ic_cup(c, x, y, r, col, base): c.poly([(x - r * .8, y - r * .2), (x + r * .6, y - r * .2), (x + r * .4, y + r * .55), (x - r * .6, y + r * .55)], col); c.oval(x + r * .35, y - r * .15, x + r * 1.0, y + r * .4, None, col, r * .14); c.box(x - r * 1.0, y + r * .62, x + r * .8, y + r * .76, col, 2); [c.line([(x + d * r + r * .12 * math.sin(t * 4), y - r * (.35 + .22 * t)) for t in np.linspace(0, 2.6, 14)], col, r * .09) for d in (-.45, -.1, .25)]
def ic_shuttle(c, x, y, r, col, base): c.poly([(x - r * 1.2, y), (x - r * .5, y - r * .38), (x + r * .5, y - r * .38), (x + r * 1.2, y), (x + r * .5, y + r * .38), (x - r * .5, y + r * .38)], col); c.box(x - r * .45, y - r * .18, x + r * .45, y + r * .18, base)
def ic_wheel(c, x, y, r, col, base): c.oval(x - r * .85, y - r * .85, x + r * .85, y + r * .85, None, col, r * .16); [c.line([(x, y), (x + r * .8 * math.cos(a), y + r * .8 * math.sin(a))], col, r * .10) for a in np.arange(8) * math.pi / 4]; c.oval(x - r * .2, y - r * .2, x + r * .2, y + r * .2, col)
def ic_hammer(c, x, y, r, col, base): c.line([(x - r * .8, y + r * .8), (x + r * .5, y - r * .5)], col, r * .16); c.poly([(x + r * .05, y - r * .85), (x + r * .35, y - r * 1.05), (x + r * 1.0, y - r * .35), (x + r * .75, y - r * .1)], col); c.line([(x + r * .8, y + r * .8), (x - r * .5, y - r * .5)], col, r * .14); c.poly([(x - r * .35, y - r * .75), (x - r * .75, y - r * .35), (x - r * .95, y - r * .95)], col)
def ic_barrel(c, x, y, r, col, base): c.poly([(x - r * .55, y - r * .85), (x + r * .55, y - r * .85), (x + r * .78, y), (x + r * .55, y + r * .85), (x - r * .55, y + r * .85), (x - r * .78, y)], col); [c.box(x - r * .8, y + k * r - 1.5, x + r * .8, y + k * r + 1.5, base) for k in (-.5, .5)]


fascia('f_baker', 0, 0, '4a2f1e', 'e3c27a', 'BÄCKEREI', 'goud', 58, 'c79a4e', 'KONDITOREI  ·  G. AHRENDT  ·  SEIT 1911', ('1c110a', 2), ic_pretzel, 8)
fascia('f_mill', 1, 0, '5a4a34', 'efe4c4', 'KORNMÜHLE', 'bod', 58, 'd9c79a', 'MEHL  ·  SCHROT  ·  KLEIE', ('241c12', 2), ic_wheel, 9)
fascia('f_tannery', 0, 1, '4a2a1a', 'e6c88a', 'GERBEREI', 'slabx', 54, 'b98d4c', 'HÄUTE  ·  FELLE  ·  SOHLLEDER', ('1a0e07', 2), track=10)
fascia('f_inn', 1, 1, '2c3f2c', 'ead9a6', 'Zum Salzgrafen', 'black', 66, 'c9a655', 'GASTHAUS  ·  FREMDENZIMMER  ·  GUTE KÜCHE', ('0e170e', 2), ic_barrel)
fascia('f_pharmacy', 0, 2, 'e6e0cd', '1d3b2d', 'Löwen-Apotheke', 'black', 66, '7a5a2a', None, None, ic_mortar)
fascia('f_smith', 1, 2, '23262a', 'd9d4c6', 'SCHMIEDE', 'slabx', 54, '8b8f92', 'HUFBESCHLAG  ·  LANDMASCHINEN', None, ic_anvil, 8)
fascia('f_weaver', 0, 3, '27405c', 'efe4c4', 'Handweberei', 'fork', 60, 'c9b273', None, ('101c2a', 2), ic_shuttle)
fascia('f_customs', 1, 3, 'd9d2bd', '2a2a28', 'ZOLLAGENTUR', 'fut', 54, '6b2320', 'SPEDITION  ·  LAGERUNG  ·  VERZOLLUNG', track=9)
fascia('f_garage', 0, 4, '2d4b63', 'f0ead6', 'OMNIBUSBETRIEBSHOF', 'futc', 66, 'd6c25a', None, None, ic_wheel, 9)
fascia('f_fuel', 1, 4, 'e9e2cc', 'b3271f', 'TANKSTELLE', 'gillu', 50, '1f3f6b', 'REIFEN  ·  ÖL  ·  WAGENPFLEGE', track=6)
fascia('f_scales', 0, 5, '5b5a50', 'efe9d2', 'RÜBENWAAGE', 'slab', 54, 'd6d0b4', 'ANMELDUNG AM FENSTER  ·  MOTOR ABSTELLEN', track=8)
fascia('f_mason', 1, 5, '6d6a62', 'f0ece0', 'STEINMETZ', 'bod', 58, 'dcd6c4', 'GRABMALE  ·  TREPPEN  ·  FENSTERBÄNKE', ('34322d', 2), ic_hammer, 9)
fascia('f_brick', 0, 6, '7a3524', 'f0e2c4', 'ZIEGELEI TONBERG', 'slabx', 52, 'e4c9a0', 'MAUERZIEGEL  ·  DACHZIEGEL  ·  TONROHRE', ('32130c', 2), track=4)
fascia('f_bank', 1, 6, '20332a', 'e2d6ae', 'STADTSPARKASSE', 'got', 50, 'b7a566', track=10)
fascia('f_drugs', 0, 7, 'dfd6be', '7c2430', 'DROGERIE WENDT', 'gill', 58, '7c2430', track=6)
fascia('f_school', 1, 7, 'd8d0ba', '26303a', 'STÄDTISCHE GEWERBESCHULE', 'goud', 52, '26303a', track=3)
fascia('f_print', 0, 8, '25282c', 'e6dcc0', 'DRUCKEREI', 'bodp', 62, 'b9ad8e', track=5)
fascia('f_goods', 1, 8, '35412f', 'ece4cb', 'GÜTERABFERTIGUNG', 'futc', 66, 'c8c1a2', track=9)


# ---- enamel plates, 256 x 384 (24 x 36 u)
def frame(c, col, w=5, i=6): c.box(i, i, c.w - i, c.h - i, None, 8, col, w)


@cell(SIGN, 'e_coffee', 0, 904, 256, 384, 'enamel', '6d2a16')
def _(c): frame(c, 'e8cf8e'); c.oval(38, 96, 218, 276, 'e8cf8e'); ic_cup(c, 132, 200, 62, '4a1c0e', 'e8cf8e'); c.text(128, 58, 'TILIA', 'coop', 66, 'f4e6bd', 214, shade=('2c0f07', 3)); c.text(128, 306, 'Malzkaffee', 'brush', 50, 'f4e6bd', 214); c.text(128, 351, 'KRÄFTIG UND GESUND', 'futc', 21, 'e8cf8e', 206, track=1)
@cell(SIGN, 'e_polish', 256, 904, 256, 384, 'enamel', '1d2f55')
def _(c): frame(c, 'e9c63f'); c.text(128, 50, 'FALKENBERG', 'fut', 38, 'e9c63f', 216, track=2); ic_shoe(c, 104, 186, 82, '0c0c0e', '1d2f55'); c.line([(82, 128), (90, 186)], 'c9d2e2', 5); c.oval(150, 118, 226, 194, 'b3271f', 'e9c63f', 4); c.text(188, 156, 'schwarz', 'brush', 24, 'f3ead0', 62); c.text(128, 300, 'Schuhcreme', 'brush', 48, 'f3ead0', 214); c.text(128, 346, 'GLÄNZT BEI JEDEM WETTER', 'futc', 21, 'e9c63f', 212)
@cell(SIGN, 'e_soda', 512, 904, 256, 384, 'enamel', 'd8d9c4')
def _(c):
    frame(c, '1f5a3c'); c.poly([(108, 96), (108, 60), (148, 60), (148, 96), (168, 150), (168, 270), (88, 270), (88, 150)], '2d7a4e'); c.box(104, 48, 152, 62, 'b3271f', 3); c.box(88, 172, 168, 236, 'f2edd6'); c.text(128, 204, 'Waldperle', 'brush', 26, '1f5a3c', 74); [c.oval(x, y, x + r, y + r, 'eef2ea') for x, y, r in ((40, 120, 12), (58, 160, 8), (196, 110, 14), (208, 170, 9), (44, 220, 10), (200, 230, 12))]
    c.text(128, 306, 'Waldperle', 'coop', 46, '1f5a3c', 220); c.text(128, 350, 'DIE BRAUSE AUS DEN BERGEN', 'futc', 21, 'b3271f', 214)
@cell(SIGN, 'e_match', 768, 904, 256, 384, 'enamel', 'b3271f')
def _(c): frame(c, 'f0d95c'); c.line([(128, 268), (128, 150)], 'e2c79a', 13); c.poly([(128, 62), (158, 116), (150, 150), (128, 164), (106, 150), (98, 116)], 'f0d95c'); c.poly([(128, 96), (142, 128), (128, 152), (114, 128)], 'f7f0d0'); c.text(128, 300, 'BLITZ', 'gillu', 56, 'f7f0d0', 214, shade=('4c0f0b', 3)); c.text(128, 348, 'SICHERHEITSZÜNDHÖLZER', 'futc', 22, 'f0d95c', 212)
@cell(SIGN, 'e_soap', 1024, 904, 256, 384, 'enamel', '3a78a0')
def _(c): frame(c, 'f2f0e4'); [c.oval(x - r, y - r, x + r, y + r, None, 'e9f2f4', 3) for x, y, r in ((70, 110, 26), (190, 96, 34), (212, 176, 16), (52, 190, 18), (128, 76, 14))]; c.poly([(66, 178), (170, 162), (200, 190), (200, 240), (96, 258), (66, 226)], 'e9dfb8'); c.poly([(66, 178), (170, 162), (200, 190), (96, 206)], 'f6efd2'); c.text(148, 226, 'FLOCKE', 'fut', 26, '3a78a0', 94, spin=9); c.text(128, 302, 'FLOCKE', 'fut', 58, 'f7f5ea', 214, track=2); c.text(128, 350, 'KERNSEIFE  ·  EIN PFUND', 'futc', 22, 'f2f0e4', 212)
@cell(SIGN, 'e_oil', 1280, 904, 256, 384, 'enamel', 'e8b93a')
def _(c): frame(c, '20242a'); c.oval(58, 66, 198, 206, '20242a'); c.oval(72, 80, 184, 192, 'e8b93a'); ic_wheel(c, 128, 136, 56, '20242a', 'e8b93a'); c.text(128, 252, 'ROTOR', 'gillu', 48, '20242a', 216); c.text(128, 306, 'MOTORÖL', 'futc', 46, 'b3271f', 200, track=3); c.text(128, 348, 'WINTERFEST BIS -30°', 'futc', 21, '20242a', 206)
@cell(SIGN, 'e_seed', 1536, 904, 256, 384, 'enamel', 'efe6c6')
def _(c):
    frame(c, '3c5a2a')
    for x in (84, 128, 172):
        c.line([(x, 236), (x + (x - 128) * .35, 96)], '8a6a22', 4)
        for k in (.55, .68, .81, .94, 1.05):
            for s in (-1, 1): m = x + (x - 128) * .35 * k; c.oval(m - 9 + s * 8, 236 - 140 * k - 12, m + 9 + s * 8, 236 - 140 * k + 10, 'c9962e')
    c.box(76, 176, 180, 198, '3c5a2a', 4); c.text(128, 270, 'THALHEIMER', 'slabx', 38, '3c5a2a', 214); c.text(128, 310, 'SAATGUT', 'slabx', 38, 'b3271f', 180, track=3); c.text(128, 350, 'FUTTERMITTEL  ·  DÜNGER', 'futc', 21, '3c5a2a', 210)
@cell(SIGN, 'e_beer', 1792, 904, 256, 384, 'enamel', '1c4a34')
def _(c): frame(c, 'e2c26a'); c.oval(46, 52, 210, 216, 'e2c26a'); c.oval(54, 60, 202, 208, 'f3ead0'); ic_barrel(c, 128, 134, 60, '7a4a1e', 'e2c26a'); c.text(128, 254, 'Salzgraf', 'black', 60, 'f3ead0', 214, shade=('0b2017', 3)); c.text(128, 306, 'BRÄU', 'goud', 44, 'e2c26a', 160, track=8); c.text(128, 350, 'VOM FASS UND IN FLASCHEN', 'futc', 21, 'f3ead0', 212)


# ---- third band: things with a face of their own
@cell(SIGN, 'm_price', 0, 1292, 320, 512, 'enamel', 'e9e2cc')
def _(c):
    c.box(0, 0, 320, 88, '1f3f6b'); c.text(160, 46, 'TANKEN', 'gillu', 46, 'f3ead0', 290)
    for k, (a, b, col) in enumerate((('NORMAL', '0,93', '20242a'), ('SUPER', '1,02', 'b3271f'), ('DIESEL', '0,88', '1f3f6b'), ('GEMISCH', '1,24', '3c5a2a'))): y = 104 + k * 84; c.box(16, y, 304, y + 74, 'f7f3e4', 4, '8b8672', 2); c.text(28, y + 38, a, 'fut', 30, col, 130, 'lm'); c.text(292, y + 38, b, 'sansn', 62, '20242a', 140, 'rm')
    c.text(160, 458, 'PREISE JE LITER', 'futc', 24, '20242a', 290, track=1); c.text(160, 488, 'ABGABE NUR AUF BEZUGSCHEIN', 'futc', 24, 'b3271f', 290)
@cell(SIGN, 'm_pump', 320, 1292, 224, 512, 'enamel', 'c8b89a')
def _(c):
    c.box(18, 20, 206, 150, 'f2eedd', 6, '55524a', 4); c.oval(56, 26, 168, 138, 'fbf8ec', '20242a', 3); [c.line([(112 + 50 * math.sin(a), 82 - 50 * math.cos(a)), (112 + 42 * math.sin(a), 82 - 42 * math.cos(a))], '20242a', 2.5) for a in np.arange(20) * math.pi / 10]; [c.text(112 + 33 * math.sin(k * math.pi / 5), 82 - 33 * math.cos(k * math.pi / 5), str(k), 'sansn', 13, '20242a') for k in range(10)]; c.line([(112, 82), (138, 52)], 'b3271f', 3.5); c.oval(106, 76, 118, 88, '20242a')
    c.box(28, 164, 196, 200, '20242a', 3); [c.box(34 + k * 32, 168, 62 + k * 32, 196, 'f2eedd' if k < 4 else 'b3271f', 2) for k in range(5)]; [c.text(48 + k * 32, 182, t, 'sansn', 26, '20242a' if k < 4 else 'f2eedd') for k, t in enumerate('00417')]
    c.box(28, 214, 196, 262, 'b3271f', 4); c.text(112, 239, 'NORMAL', 'gillu', 30, 'f7f0d0', 156); c.text(112, 284, 'JE LITER  0,93', 'futc', 22, '20242a', 170); c.box(40, 306, 184, 316, '55524a', 2); [c.box(40, 440 + k * 14, 184, 446 + k * 14, '55524a', 2) for k in range(4)]; c.text(112, 344, 'RAUCHEN', 'fut', 24, 'b3271f', 160); c.text(112, 370, 'VERBOTEN', 'fut', 24, 'b3271f', 160); c.text(112, 410, 'Motor abstellen', 'futl', 19, '20242a', 160)
@cell(SIGN, 'm_post', 544, 1292, 256, 256, 'enamel', 'd8a91c')
def _(c): c.oval(70, 84, 186, 150, None, '191713', 7); c.box(118, 60, 140, 96, 'd8a91c'); c.poly([(150, 96), (214, 84), (214, 112), (150, 106)], '191713'); c.text(128, 196, 'BRIEFE', 'fut', 32, '191713', 180, track=2); c.box(48, 24, 208, 40, '191713', 4)
@cell(SIGN, 'm_posth', 544, 1548, 256, 128, 'enamel', 'efe9d6')
def _(c):
    c.text(128, 22, 'LEERUNG', 'fut', 22, '191713', 220, track=2); c.text(128, 114, 'BIS AUF WEITERES EINGESTELLT', 'futc', 15, 'b3271f', 226)
    for k, (a, b) in enumerate((('Mo–Fr', '8.00  16.30'), ('Sa'       , '11.00'), ('So', '—'))): c.text(30, 48 + k * 22, a, 'futc', 20, '191713', 120, 'lm'); c.text(226, 48 + k * 22, b, 'futc', 20, '191713', 100, 'rm')
@cell(SIGN, 'm_cig', 800, 1292, 288, 400, 'enamel', '8f2a22')
def _(c):
    c.box(10, 10, 278, 62, 'efe3c0', 4); c.text(144, 37, 'CIGARETTEN', 'fut', 34, '8f2a22', 250, track=1); names = ('Nordkap', 'Delta', 'Kurier', 'Samt', 'Palette', 'Anker')
    for k in range(6): x = 14 + k * 44; col = ('1f3f6b', 'f2eedd', 'b3271f', 'e2c26a', '2d6a4e', 'd9d4c6')[k]; c.box(x, 78, x + 38, 150, '1a1a1a', 2); c.box(x + 3, 82, x + 35, 146, col, 2); c.text(x + 19, 114, names[k], 'futc', 18, 'f2eedd' if k in (0, 2, 4) else '20242a', 56, spin=90); c.box(x + 2, 156, x + 36, 176, 'c9c4b4', 2, '55524a', 1.5); c.text(x + 19, 166, '3,–', 'sansn', 15, '20242a')
    for k in range(6): x = 14 + k * 44; c.box(x, 196, x + 38, 262, 'b9b4a6', 3, '4a4740', 2); c.box(x + 8, 214, x + 30, 224, '3a3833', 3)
    c.box(14, 280, 170, 316, 'c9c4b4', 3, '4a4740', 2); c.text(92, 298, 'Ohne Rückgeld', 'futc', 19, '20242a', 140); c.oval(196, 276, 236, 316, 'c9c4b4', '4a4740', 3); c.box(212, 286, 220, 306, '20242a'); c.text(144, 350, 'Abgabe an Jugendliche', 'futl', 18, 'efe3c0', 260); c.text(144, 372, 'unter 16 Jahren verboten', 'futl', 18, 'efe3c0', 260)
@cell(SIGN, 'm_hat', 1088, 1292, 256, 256, 'enamel', '5a1f22')
def _(c): c.oval(6, 6, 250, 250, 'ead9b0'); c.oval(18, 18, 238, 238, '5a1f22'); ic_hat(c, 128, 124, 78, 'ead9b0', '5a1f22')
@cell(SIGN, 'm_boot', 1344, 1292, 256, 256, 'enamel', '3a2a1c')
def _(c): c.oval(6, 6, 250, 250, 'e6c88a'); c.oval(18, 18, 238, 238, '3a2a1c'); ic_shoe(c, 108, 130, 74, 'e6c88a', '3a2a1c')
@cell(SIGN, 'm_cup', 1600, 1292, 256, 256, 'enamel', '1f3a2c')
def _(c): c.oval(6, 6, 250, 250, 'e9ddb4'); c.oval(18, 18, 238, 238, '1f3a2c'); ic_cup(c, 136, 134, 78, 'e9ddb4', '1f3a2c')
@cell(SIGN, 'm_phone', 1856, 1292, 192, 256, 'enamel', 'd8a91c')
def _(c): frame(c, '191713', 4); c.line([(50, 150), (54, 96), (96, 70), (138, 96), (142, 150)], '191713', 20); c.box(34, 140, 68, 176, '191713', 6); c.box(124, 140, 158, 176, '191713', 6); c.text(96, 218, 'FERNSPRECHER', 'futc', 26, '191713', 160)


HOURS = (('BÄCKEREI', 'Mo–Fr  6–12.30  15–18', 'Sa  6–12', 'BROT NUR AUF MARKEN'), ('KOLONIALWAREN', 'Mo–Fr  8–12  14.30–18', 'Sa  8–12.30', 'Mittwoch nachm. geschl.'), ('APOTHEKE', 'Mo–Fr  8–12.30  15–18.30', 'Sa  8–12.30', 'Nachtglocke rechts'), ('SATTLEREI', 'Mo–Fr  7–12  13–17', 'Sa  nach Absprache', 'Bitte klopfen'),
         ('GASTHAUS', 'täglich ab 10 Uhr', 'Dienstag Ruhetag', 'Warme Küche 12–14  18–21'), ('SPRECHSTUNDE', 'Mo Di Do Fr  8–11', 'Mo Do  16–18', 'Hausbesuche nach Anruf'), ('TANKSTELLE', 'Mo–Sa  7–19', 'So  9–12', 'Bitte läuten'), ('ZOLLAGENTUR', 'Mo–Fr  7–17', 'Sa  7–12', 'Papiere bereithalten'))
for _k, _h in enumerate(HOURS):
    def _f(c, h=_h, k=_k):
        ink = '20242a' if k % 2 else 'f0ead6'; frame(c, ink, 2.5, 5); c.text(c.w / 2, 26, h[0], 'fut', 26, ink, c.w - 30, track=1); c.line([(20, 46), (c.w - 20, 46)], ink, 1.5); c.text(c.w / 2, 66, 'Geöffnet', 'brush', 24, ink); c.text(c.w / 2, 92, h[1], 'futc', 21, ink, c.w - 28); c.text(c.w / 2, 116, h[2], 'futc', 21, ink, c.w - 28); c.text(c.w / 2, 144, h[3], 'futc', 19, 'b3271f' if k % 2 else 'e8c25a', c.w - 28)
    SIGN['h%d' % _k] = (1088 + (_k % 4) * 240, 1552 + (_k // 4) * 168, 236, 164, 'enamel', _f, ('24352e', 'e9e3cf', '2a3b52', 'efe6c6', '4a2420', 'e6e6dc', '33363a', 'e4dcc2')[_k])
_no = lambda c: None
for _n, _x, _y, _w, _h, _kind, _b in (('iron', 544, 1680, 252, 124, 'iron', '1d1d1e'), ('gold', 800, 1696, 284, 108, 'plain', 'b98a35'), ('lack_g', 0, 1808, 508, 236, 'wood', '2b4a3a'), ('lack_w', 512, 1808, 508, 236, 'wood', 'cfc7b2'), ('steelred', 1024, 1892, 252, 152, 'enamel', '9a2a20'), ('steelcream', 1280, 1892, 252, 152, 'enamel', 'd8cfb4'),
                                   ('steelyellow', 1536, 1892, 252, 152, 'enamel', 'd8a91c'), ('steelgrey', 1792, 1892, 252, 152, 'enamel', '6a6d6c')): SIGN[_n] = (_x, _y, _w, _h, _kind, _no, _b)


# ================================================================ paper, chalk, goods, windows. Posters 256 x 352 (23 x 32 u)
def poster(name, k, base, kind='paper'): return cell(PRINT, name, (k % 8) * 256, (k // 8) * 352, 256, 352, kind, base)


@poster('p_film', 0, '16233a')
def _(c): c.poly([(0, 210), (60, 150), (110, 190), (170, 120), (256, 200), (256, 262), (0, 262)], '2c4a63'); c.oval(168, 40, 226, 98, 'e8d9a0'); c.line([(20, 236), (120, 214), (236, 240)], 'e8d9a0', 3); c.text(128, 34, 'LICHTSPIELE', 'fut', 32, 'e8d9a0', 230, 'mm', 2); c.text(128, 142, 'Das Haus', 'brush', 48, 'f2ead0', 200, shade=('0a1020', 2)); c.text(128, 182, 'am Fluß', 'brush', 48, 'f2ead0', 200, shade=('0a1020', 2)); c.box(0, 262, 256, 352, 'b3271f'); c.text(128, 288, 'FR  SA  SO  19.30 UHR', 'futc', 28, 'f2ead0', 236); c.text(128, 322, '4. – 6. DEZEMBER 1987', 'futc', 25, 'f2ead0', 236)
@poster('p_dance', 1, 'ece0bf')
def _(c): c.box(0, 0, 256, 74, '1c4a34'); c.text(128, 38, 'TANZ', 'gillu', 58, 'ece0bf', 220, track=6); c.text(128, 100, 'in den', 'brush', 34, '7a2a22'); c.text(128, 146, 'Advent', 'black', 68, '7a2a22', 230); c.poly([(128, 178), (150, 214), (138, 214), (160, 246), (96, 246), (118, 214), (106, 214)], '1c4a34'); c.text(128, 268, 'Gasthaus Zum Salzgrafen', 'goud', 22, '20242a', 236); c.text(128, 296, 'Sonnabend, 28. November, 20 Uhr', 'futc', 20, '20242a', 236); c.text(128, 324, 'Es spielt die Kapelle Rohrbach', 'futc', 21, '7a2a22', 236)
@poster('p_circus', 2, 'e8b93a')
def _(c):
    [c.poly([(128, 40), (-60 + k * 50, 230), (-35 + k * 50, 230)], 'b3271f') for k in range(8)]; c.box(0, 226, 256, 352, 'b3271f'); c.poly([(128, 26), (134, 52), (122, 52)], '1d2f55'); c.text(128, 128, 'ZIRKUS', 'slabx', 58, '1d2f55', 236, shade=('f7f0d0', 2)); c.text(128, 182, 'BARKOWSKI', 'slabx', 44, '1d2f55', 240, shade=('f7f0d0', 2)); c.text(128, 252, 'Pferde · Artisten · Clowns', 'brush', 28, 'f7f0d0', 236); c.text(128, 288, 'FESTWIESE AN DER BRÜCKE', 'futc', 24, 'f7f0d0', 236); c.text(128, 320, '10. bis 18. OKTOBER', 'futc', 26, 'e8b93a', 236)
@poster('p_choir', 3, 'd9dcd8')
def _(c): c.box(12, 12, 244, 340, None, 0, '26303a', 2.5); c.text(128, 52, 'Adventskonzert', 'black', 44, '26303a', 224); c.poly([(128, 84), (150, 130), (150, 196), (106, 196), (106, 130)], '26303a'); c.box(122, 150, 134, 196, 'd9dcd8', 5); c.text(128, 224, 'KIRCHENCHOR UND POSAUNEN', 'futc', 21, '26303a', 222); c.text(128, 252, 'Leitung: Kantor M. Weiß', 'goud', 20, '26303a', 222); c.text(128, 286, 'Sonntag, 29. November', 'goud', 23, '7a2a22', 222); c.text(128, 314, '17 Uhr  ·  Stadtkirche', 'goud', 22, '7a2a22', 222)
@poster('p_coal', 4, 'c9b48c')
def _(c): c.text(128, 44, 'KOHLEN', 'slabx', 56, '20242a', 236); c.text(128, 88, 'FÜR ALLE!', 'slabx', 38, 'b3271f', 236); c.poly([(30, 212), (66, 146), (110, 124), (152, 118), (196, 150), (228, 212)], '20242a'); [c.poly([(x, y), (x + 22, y - 8), (x + 30, y + 10), (x + 6, y + 18)], '45464a') for x, y in ((70, 160), (110, 142), (146, 160), (90, 188), (134, 190), (172, 184))]; c.text(128, 236, 'Ausgabe am Güterschuppen', 'goud', 22, '20242a', 236); c.text(128, 264, 'jeden Dienstag 8 bis 11 Uhr', 'goud', 22, '20242a', 236); c.text(128, 298, '2 ZENTNER JE HAUSHALT', 'futc', 25, 'b3271f', 236); c.text(128, 326, 'Säcke und Karren mitbringen', 'goud', 19, '20242a', 230)
@poster('p_curfew', 5, 'c8402f')
def _(c): c.box(10, 10, 246, 342, None, 0, '191713', 4); c.text(128, 44, 'BEKANNTMACHUNG', 'futc', 34, '191713', 220, track=1); c.text(128, 96, 'SPERRSTUNDE', 'slabx', 38, '191713', 224); c.text(128, 146, '20 – 6 UHR', 'slabx', 44, 'f2e6cc', 224); [c.text(128, 188 + k * 21, s, 'book', 17, '191713', 216) for k, s in enumerate(('Wer sich nach 20 Uhr im Freien', 'aufhält, wird festgenommen.', 'Licht ist zu verdunkeln.', 'Keller sind offen zu halten.'))]; c.text(128, 290, 'Der Ortskommandant', 'book', 19, '191713', 216); c.line([(70, 318), (96, 306), (112, 322), (140, 304), (160, 320), (192, 308)], '1d2f55', 2.5)
@poster('p_match', 6, 'f0ead2')
def _(c): c.oval(74, 66, 182, 174, 'e9e2c8', '20242a', 4); c.poly([(128, 98), (150, 114), (142, 140), (114, 140), (106, 114)], '20242a'); [c.line([(128 + 24 * math.sin(a), 120 - 24 * math.cos(a)), (128 + 52 * math.sin(a), 120 - 52 * math.cos(a))], '20242a', 4) for a in np.arange(5) * 2 * math.pi / 5]; c.text(128, 38, 'FUSSBALL', 'gillu', 40, '1d2f55', 232); c.text(128, 206, 'SV SALZTAL', 'futc', 40, '20242a', 236); c.text(128, 236, 'gegen', 'brush', 24, 'b3271f'); c.text(128, 266, 'TUS BERGHEIM', 'futc', 40, '20242a', 236); c.box(0, 294, 256, 352, '1d2f55'); c.text(128, 322, 'SONNTAG 14 UHR', 'futc', 32, 'f0ead2', 230)
@poster('p_cat', 7, 'e9e4d6')
def _(c):
    c.text(128, 38, 'ENTLAUFEN!', 'slabx', 38, 'b3271f', 230); c.oval(76, 128, 180, 204, '6b5a45'); c.oval(92, 78, 164, 144, '7a6850'); c.poly([(94, 100), (98, 62), (122, 86)], '7a6850'); c.poly([(162, 100), (158, 62), (134, 86)], '7a6850'); [c.line([(104 + k * 16, 84), (108 + k * 14, 104)], '3c3024', 4) for k in range(4)]; c.oval(106, 104, 120, 116, 'd6c25a'); c.oval(136, 104, 150, 116, 'd6c25a'); c.oval(111, 105, 115, 115, '191713'); c.oval(141, 105, 145, 115, '191713'); c.poly([(123, 122), (133, 122), (128, 129)], 'b0766a'); [c.line([(84 + k * 22, 146 + (k % 2) * 6), (90 + k * 22, 186)], '3c3024', 5) for k in range(5)]
    [c.text(128, 228 + k * 24, s, 'hand', 18, '1d2f55', 232) for k, s in enumerate(('Grau getigerter Kater,', 'hört auf den Pfiff.', 'Seit Montag fort.', 'Finderlohn: 1 Schinken', 'Mühlgasse 3'))]
@poster('p_slaughter', 8, 'e6d9b8')
def _(c): c.text(128, 46, 'Schlachtfest', 'black', 56, '7a2a22', 236); c.oval(52, 100, 196, 184, 'd59a88'); c.oval(168, 112, 222, 162, 'd59a88'); c.oval(204, 128, 228, 152, 'b87466'); c.poly([(178, 116), (186, 92), (200, 114)], 'b87466'); [c.box(x, 172, x + 16, 204, 'b87466', 3) for x in (74, 100, 146, 170)]; c.text(128, 232, 'Wellfleisch · Blutwurst · Sauerkraut', 'goud', 20, '20242a', 236); c.text(128, 262, 'Freitag ab 11 Uhr', 'goud', 26, '20242a', 230); c.text(128, 298, 'GASTHAUS', 'futc', 24, '7a2a22'); c.text(128, 326, 'ZUM SALZGRAFEN', 'futc', 28, '7a2a22', 230)
@poster('p_fire', 9, '9c2620')
def _(c): c.text(128, 44, 'FEUERWEHRBALL', 'futc', 40, 'f0d95c', 236); c.poly([(128, 74), (176, 146), (164, 196), (128, 216), (92, 196), (80, 146), (106, 130)], 'e8862a'); c.poly([(128, 120), (152, 162), (128, 204), (104, 162)], 'f0d95c'); c.text(128, 246, '75 Jahre', 'brush', 42, 'f2ead0'); c.text(128, 282, 'FREIWILLIGE FEUERWEHR', 'futc', 24, 'f2ead0', 236); c.text(128, 316, 'Turnhalle · Eintritt 5,–', 'goud', 22, 'f0d95c', 230)
@poster('p_read', 10, '8fa39a')
def _(c): c.poly([(38, 96), (128, 114), (218, 96), (218, 196), (128, 214), (38, 196)], 'f0ead6'); c.line([(128, 114), (128, 214)], '26303a', 3); [c.line([(50, 118 + k * 14), (116, 130 + k * 14)], '8b8672', 2) for k in range(5)]; [c.line([(140, 130 + k * 14), (206, 118 + k * 14)], '8b8672', 2) for k in range(5)]; c.text(128, 48, 'VOLKSBÜCHEREI', 'bod', 30, '20242a', 236); c.text(128, 246, 'Lesen im Warmen', 'brush', 38, '20242a', 236); c.text(128, 284, 'Lesesaal geheizt', 'goud', 22, '20242a'); c.text(128, 312, 'Mo und Do 14 bis 18 Uhr', 'goud', 21, '20242a', 230)
@poster('p_notice', 11, 'ebe6d4')
def _(c):
    c.text(128, 32, 'DER BÜRGERMEISTER', 'futc', 26, '20242a', 226); c.line([(18, 50), (238, 50)], '20242a', 2); r = np.random.default_rng(3); c.text(18, 72, 'Betr.: Räum- und Streupflicht', 'type', 14, '20242a', 220, 'lm')
    for k, s in enumerate(('Die Anlieger haben Gehwege', 'bis 7 Uhr von Schnee zu', 'räumen und mit Asche oder', 'Sand zu streuen.', '', 'Betr.: Lebensmittelmarken', 'Ausgabe ab Mittwoch im', 'Rathaus, Zimmer 4, gegen', 'Vorlage des Ausweises.', '', 'Betr.: Brunnen', 'Das Wasser ist abzukochen.')): c.text(18, 94 + k * 17, s, 'type', 14, '20242a', 222, 'lm')
    c.oval(172, 284, 232, 344, None, '1d2f55', 3); c.text(202, 314, 'STADT', 'futc', 15, '1d2f55'); c.text(80, 322, 'gez. Harms', 'hand', 18, '1d2f55')
@poster('p_bus', 12, 'f2eedc')
def _(c):
    c.box(0, 0, 256, 48, 'd6b52a'); c.text(128, 25, 'KRAFTVERKEHR', 'fut', 30, '20242a', 236, track=1); c.text(128, 64, 'Winterfahrplan 1987/88', 'goud', 20, '20242a', 236)
    for k in range(13):
        y = 82 + k * 19
        if k % 2: c.box(8, y, 248, y + 19, 'e2dcc2')
    for k, s in enumerate(('Markt', 'Bahnhof', 'Mühle', 'Kaserne', 'Zollhaus', 'Oberdorf', 'Bergheim')): [c.text(12, 91 + k * 38, s, 'futc', 17, '20242a', 74, 'lm')]; [c.text(106 + j * 32, 91 + k * 38 + 0, '%d.%02d' % (5 + j * 3 + (k * 7 + 10) // 60, (k * 7 + 10) % 60), 'sansn', 14, '20242a', 30) for j in range(5)]
    c.line([(12, 336), (244, 90)], 'b3271f', 6); c.text(128, 214, 'EINGESTELLT', 'slabx', 32, 'b3271f', 230, spin=42)
@poster('p_menu', 13, 'efe6cc')
def _(c):
    c.box(9, 9, 247, 343, None, 0, '7a4a1e', 3); c.text(128, 38, 'Speisekarte', 'black', 42, '7a2a22', 216)
    for k, (a, b) in enumerate((('Erbsensuppe mit Speck', '3,20'), ('Linseneintopf', '3,50'), ('Bratkartoffeln, Sülze', '5,80'), ('Hirschgulasch, Klöße', '9,40'), ('Sauerbraten', '10,50'), ('Käsebrot', '2,80'), ('', ''), ('Salzgraf Bräu 0,5 l', '2,10'), ('Korn 2 cl', '1,40'), ('Grog', '3,00'), ('Malzkaffee', '1,20'))): c.text(22, 74 + k * 22, a, 'goud', 17, '20242a', 158, 'lm'); c.text(234, 74 + k * 22, b, 'goud', 17, '20242a', 60, 'rm')
    c.text(128, 326, 'Nur solange Vorrat reicht!', 'hand', 16, 'b3271f', 214)
@poster('p_offer', 14, 'f2e3a0')
def _(c): c.text(128, 44, 'Frisch', 'brush', 58, 'b3271f'); c.text(128, 92, 'EINGETROFFEN', 'futc', 34, '20242a', 230); [c.text(20, 140 + k * 36, a, 'chalk', 21, '1d2f55', 140, 'lm') or c.text(238, 140 + k * 36, b, 'chalk', 24, 'b3271f', 84, 'rm') for k, (a, b) in enumerate((('Salzheringe', '–,45'), ('Weißkohl', '–,30'), ('Lampenöl', '1,80'), ('Kerzen', '–,60'), ('Trockenerbsen', '1,10')))]; c.text(128, 326, 'Bitte Gefäße mitbringen!', 'hand', 17, '20242a', 230)
@poster('p_hiring', 15, 'dfe0d2')
def _(c): c.box(12, 12, 244, 340, None, 0, '7a3524', 4); c.text(128, 50, 'ZIEGELEI TONBERG', 'slabx', 28, '7a3524', 220); c.text(128, 90, 'SUCHT', 'slab', 32, '20242a'); [c.text(128, 132 + k * 30, s, 'goud', 25, '20242a', 220) for k, s in enumerate(('2 Brenner', '1 Kutscher', '3 Handlanger'))]; c.text(128, 236, 'Lohn nach Tarif', 'goud', 22, '20242a'); c.text(128, 264, 'Deputatkohle frei', 'goud', 22, '20242a'); c.text(128, 306, 'Melden beim Pförtner', 'brush', 28, '7a3524', 220)


# ---- chalk boards 192 x 300, slates 120 x 76, small cards
def board_(name, k, head, rows, foot=None):
    @cell(PRINT, name, k * 196, 704, 192, 300, 'chalk', '23282a')
    def f(c):
        c.text(96, 34, head, 'brush', 40, 'eee9da', 176); c.line([(24, 58), (92, 62), (170, 57)], 'd9c46a', 3)
        for i, r in enumerate(rows): (c.text(12, 84 + i * 31, r[0], 'chalk', 18, 'eee9da', 120, 'lm'), c.text(182, 84 + i * 31, r[1], 'chalk', 19, 'd9c46a', 62, 'rm')) if isinstance(r, tuple) else c.text(96, 84 + i * 31, r, 'chalk', 20, 'eee9da', 176)
        if foot: c.text(96, 272, foot, 'brush', 27, 'c97a5e', 176)
board_('c_bread', 0, 'Heute', (('Mischbrot', '1,04'), ('Roggen', '1,20'), ('Brötchen', '–,05'), ('Kringel', '–,12'), ('Stollen', '6,80')), 'ab 7 Uhr warm!')
board_('c_inn', 1, 'Mittagstisch', (('Erbsensuppe', '3,20'), ('Gulasch', '9,40'), ('Bratwurst', '4,60'), ('Grog', '3,00')), 'Es ist geheizt!')
board_('c_grocer', 2, 'Frisch da', (('Weißkohl', '–,30'), ('Kartoffeln', '–,24'), ('Hering', '–,45'), ('Honig', '4,90'), ('Lampenöl', '1,80')), None)
board_('c_smith', 3, 'Schmiede', ('Schneeketten', 'Öfen · Rohre', 'Schlitten', 'Beschlag'), 'Kommt sofort')
board_('c_scales', 4, 'Waage', (('leer', '3.140'), ('brutto', '7.920'), ('netto', '4.780'), ('Wagen 6', '')), 'Frei bis 40 t')
for _k, (_a, _b) in enumerate((('Weißkohl', '–,30'), ('Kartoffeln', '–,24'), ('Äpfel', '–,80'), ('Zwiebeln', '–,35'), ('Stück', '39,–'), ('Salz', '–,60'), ('das Paar', '64,50'), ('Pfund', '4,90'))):
    def _f(c, a=_a, b=_b): c.box(2, 2, 122, 72, None, 3, '6b5236', 5); c.text(62, 24, a, 'chalk', 17, 'eee9da', 106); c.text(62, 51, b, 'chalk', 25, 'd9c46a', 100)
    PRINT['s%d' % _k] = (984 + (_k % 4) * 128, 704 + (_k // 4) * 78, 124, 74, 'chalk', _f, '23282a')
for _k, (_t, _b, _i) in enumerate((('GESCHLOSSEN', 'efe9d6', 'b3271f'), ('Bin im Keller!', 'e9e0c0', '1d2f55'), ('KEIN BROT', 'efe9d6', '20242a'), ('GEÖFFNET', 'efe9d6', '1f5a3c'))):
    def _f(c, t=_t, i=_i): c.box(4, 4, c.w - 4, c.h - 4, None, 2, i, 2); c.text(c.w / 2, c.h / 2, t, 'hand' if 'Keller' in t else 'fut', 24, i, c.w - 24)
    PRINT['k%d' % _k] = (984 + (_k % 2) * 256, 864 + (_k // 2) * 70, 252, 66, 'paper', _f, _b)


# ---- skins of goods
def lab(c, y, cols, words):
    n = len(cols); w = c.w / n
    for k, (b, t) in enumerate(zip(cols, words)): c.box(k * w + 1, y, k * w + w - 1, y + c.h * .5, b, 0); c.text(k * w + w / 2, y + c.h * .17, t, 'futc', 22, 'f0ead6' if sum(hexc(b)) < 380 else '20242a', w - 10); c.box(k * w + 8, y + c.h * .32, k * w + w - 8, y + c.h * .36, 'f0ead6' if sum(hexc(b)) < 380 else '20242a')
@cell(PRINT, 'g_tins', 1500, 704, 544, 120, 'plain', '9a9a94')
def _(c): lab(c, 30, ('b3271f', '1f5a3c', 'e2c26a', '1d2f55', 'efe3c0', '7a3524'), ('ERBSEN', 'BOHNEN', 'KAFFEE', 'KAKAO', 'MEHL', 'TEE'))
@cell(PRINT, 'g_boxes', 1500, 828, 544, 176, 'plain', 'd9cba6')
def _(c):
    for k, (b, t) in enumerate((('b3271f', 'BLITZ'), ('3a78a0', 'FLOCKE'), ('e8b93a', 'NUDELN'), ('1f3a2c', 'TILIA'), ('efe3c0', 'ZUCKER'), ('6d2a16', 'SAGO'), ('1d2f55', 'STÄRKE'), ('d9cba6', 'GRIESS'))): x, y = (k % 4) * 136, (k // 4) * 88; c.box(x, y, x + 136, y + 88, b); i = 'f0ead6' if sum(hexc(b)) < 380 else '20242a'; c.box(x + 8, y + 8, x + 128, y + 80, None, 3, i, 2); c.text(x + 68, y + 46, t, 'fut', 32, i, 110)
def crust(w, h, seed, a, b, cuts=0):
    """bread, cork, felt: a skin from noise"""
    def f(c): pass
    return f
for _n, _x, _y, _w, _h, _b in (('g_crust', 0, 1008, 252, 124, 'a8672f'), ('g_flourcrust', 256, 1008, 252, 124, 'b98a58'), ('g_felt0', 512, 1008, 124, 124, '3a3d42'), ('g_felt1', 640, 1008, 124, 124, '5b4030'), ('g_felt2', 768, 1008, 124, 124, '4a1f24'), ('g_leather', 896, 1008, 252, 124, '5a3218'), ('g_black', 1152, 1008, 124, 124, '18181a'), ('g_glassgreen', 1280, 1008, 124, 124, '20402a'), ('g_glassbrown', 1408, 1008, 124, 124, '3e2413'),
                              ('g_clay', 1536, 1008, 252, 124, '9c5233'), ('g_white', 1792, 1008, 124, 124, 'dcd6c6'), ('g_red', 1920, 1008, 124, 124, '7e211b')): PRINT[_n] = (_x, _y, _w, _h, 'plain', _no, _b)
@cell(PRINT, 'g_bricks', 0, 1136, 508, 250, 'plain', '8f4a30')
def _(c):
    r = np.random.default_rng(8)
    for j in range(9):
        for i in range(-1, 9): x = i * 60 + (j % 2) * 30; q = r.uniform(.82, 1.14); c.box(x + 1.5, j * 28 + 1.5, x + 58.5, j * 28 + 26.5, ''.join('%02x' % int(min(255, v * q)) for v in (156, 82, 55)), 2)
@cell(PRINT, 'g_brickends', 512, 1136, 252, 250, 'plain', '30201a')
def _(c):
    r = np.random.default_rng(9)
    for j in range(9):
        for i in range(9): q = r.uniform(.80, 1.14); c.box(i * 28 + 1.5, j * 28 + 1.5, i * 28 + 26.5, j * 28 + 26.5, ''.join('%02x' % int(min(255, v * q)) for v in (156, 82, 55)), 2); [c.oval(i * 28 + 6 + a * 9, j * 28 + 6 + b * 9, i * 28 + 11 + a * 9, j * 28 + 11 + b * 9, '3a1c12') for a in (0, 1) for b in (0, 1)]
for _k, (_n, _b) in enumerate((('g_marble', 'd2cfc8'), ('g_granite', '6a625c'), ('g_sandstone', 'b59b72'), ('g_slate', '3d4248'))): PRINT[_n] = (768 + _k * 128, 1136, 124, 250, 'stone', _no, _b)
@cell(PRINT, 'g_samples', 1280, 1136, 252, 250, 'plain', '5a4a38')
def _(c): [(c.box(10 + (k % 3) * 80, 12 + (k // 3) * 78, 82 + (k % 3) * 80, 66 + (k // 3) * 78, b, 2), c.box(10 + (k % 3) * 80, 68 + (k // 3) * 78, 82 + (k % 3) * 80, 80 + (k // 3) * 78, 'efe9d6'), c.text(46 + (k % 3) * 80, 74 + (k // 3) * 78, t, 'futc', 12, '20242a', 68)) for k, (b, t) in enumerate((('cfcac2', 'MARMOR'), ('6a625c', 'GRANIT'), ('b59b72', 'SANDSTEIN'), ('3d4248', 'SCHIEFER'), ('8a7f70', 'MUSCHELKALK'), ('5b6b5e', 'SERPENTIN'), ('9a6a58', 'PORPHYR'), ('a89c88', 'TRAVERTIN'), ('2c2c30', 'BASALT')))]
@cell(PRINT, 'g_corks', 1536, 1136, 508, 250, 'plain', 'a5895f')
def _(c): pass


# ================================================================ lettering straight on the wall: x, y, w, h, function; a mask, the ink in the colour picture
def paint(name, x, y, w, h, base):
    def take(f): PAINT[name] = (x, y, w, h, 'paint', f, base); return f
    return take


@paint('w_inn', 0, 0, 2048, 230, '000000')
def _(c): c.text(1024, 78, 'Gasthaus  Zum Salzgrafen', 'black', 150, '5a1f1a', 1960); c.text(1024, 188, 'FREMDENZIMMER   ·   AUSSPANN   ·   EIGENE SCHLACHTUNG', 'goud', 50, '2f2a24', 1900, track=5)
@paint('w_brick', 0, 232, 2048, 260, '000000')
def _(c): c.text(1024, 92, 'ZIEGELEI TONBERG', 'slabx', 168, 'e9e2d0', 1980, track=14); c.text(1024, 214, 'GEGRÜNDET 1872', 'slab', 62, 'e9e2d0', 1200, track=22)
@paint('w_mason', 0, 496, 2048, 230, '000000')
def _(c): c.text(1024, 84, 'STEINMETZBETRIEB', 'bod', 150, '2b2a28', 1980, track=12); c.text(1024, 188, 'GRABMALE · TREPPEN · BRUNNEN', 'bod', 60, '2b2a28', 1700, track=10)
@paint('w_garage', 0, 730, 2048, 200, '000000')
def _(c): c.text(1024, 100, 'KRAFTVERKEHR SALZTAL', 'futc', 190, '27405c', 1980, track=20)
@paint('w_seed', 0, 934, 1020, 300, '000000')
def _(c): c.text(510, 78, 'Thalheimer Saatgut', 'coop', 92, '3c4a2a', 980); c.text(510, 172, 'WÄCHST AUCH IM SCHATTEN', 'futc', 66, '7a2a22', 960, track=4); c.text(510, 250, 'Lager: Güterschuppen, Tor 2', 'goud', 50, '3c4a2a', 900)
@paint('w_coffee', 1026, 934, 1020, 300, '000000')
def _(c): c.text(510, 92, 'Trinkt  Tilia', 'brush', 150, '5a2a18', 960); c.text(510, 214, 'MALZKAFFEE', 'slabx', 112, '5a2a18', 960, track=12)
@paint('w_smith', 0, 1238, 1020, 200, '000000')
def _(c): c.text(510, 68, 'Schmiede · Schlosserei', 'black', 104, '26262a', 980); c.text(510, 160, 'WAGENBAU UND HUFBESCHLAG', 'goud', 50, '26262a', 900, track=4)
@paint('w_goods', 1026, 1238, 1020, 200, '000000')
def _(c): c.text(510, 100, 'GÜTERABFERTIGUNG', 'futc', 150, '3a3d34', 990, track=8)
@paint('w_weigh', 0, 1442, 1020, 200, '000000')
def _(c): c.text(510, 66, 'RÜBENWAAGE', 'slabx', 104, '2c2b28', 960, track=8); c.text(510, 158, '40 t  ·  BITTE LANGSAM AUFFAHREN', 'goud', 50, '7a2a22', 940, track=2)
@paint('w_fuel', 1026, 1442, 1020, 200, '000000')
def _(c): c.text(510, 100, 'ÖL · REIFEN · TANKEN', 'gillu', 112, '8f2a22', 990, track=4)
# gold and white lettering on shop panes
@paint('v_grocer', 0, 1646, 680, 200, '000000')
def _(c): c.text(340, 56, 'E. BRANDIS', 'bod', 80, 'd6b25a', 640, track=6); c.text(340, 124, 'Kaffee · Tee · Kolonialwaren', 'brush', 52, 'ece6d2', 640); c.text(340, 174, 'EIGENE RÖSTEREI', 'futc', 32, 'd6b25a', 500, track=6)
@paint('v_hats', 684, 1646, 680, 200, '000000')
def _(c): c.text(340, 64, 'Lindner', 'brush', 112, 'd6b25a', 600); c.text(340, 146, 'HÜTE  ·  MÜTZEN  ·  PELZE', 'fut', 46, 'ece6d2', 640, track=2)
@paint('v_saddler', 1368, 1646, 680, 200, '000000')
def _(c): c.text(340, 60, 'F. KÖHLER', 'clar', 88, 'd6b25a', 600, track=6); c.text(340, 142, 'Sattler & Tapezierer', 'black', 66, 'ece6d2', 640)
@paint('v_baker', 0, 1850, 680, 196, '000000')
def _(c): c.text(340, 60, 'Konditorei', 'black', 100, 'd6b25a', 620); c.text(340, 146, 'KAFFEE  ·  KUCHEN  ·  EIS', 'fut', 46, 'ece6d2', 640, track=2)
@paint('v_pharm', 684, 1850, 680, 196, '000000')
def _(c): c.text(340, 60, 'Löwen-Apotheke', 'black', 96, 'd6b25a', 650); c.text(340, 146, 'KRÄUTER  ·  TEE  ·  SALBEN', 'fut', 44, 'ece6d2', 640, track=2)
@paint('v_inn', 1368, 1850, 680, 196, '000000')
def _(c): c.text(340, 60, 'Gaststube', 'black', 100, 'd6b25a', 600); c.text(340, 146, 'SALZGRAF BRÄU', 'goud', 54, 'ece6d2', 600, track=6)


# ================================================================ painting and writing the sheets
SOLIDS = {'g_crust': ('b57638', '6e3b17', 26), 'g_flourcrust': ('c99f6c', 'eadfc8', 20), 'g_cabbage': ('7f9a5c', 'c3cf9c', 34), 'g_potato': ('9a7a4c', '6d5230', 18), 'g_apple': ('97281f', 'b9682f', 40), 'g_onion': ('b0713a', '7f4522', 30),
          'g_marble': ('d6d3cc', '8f9196', 60), 'g_granite': ('7a716a', '3e3a38', 5), 'g_sandstone': ('bfa378', 'a5875c', 50), 'g_slate': ('454b52', '2c3036', 30), 'g_felt0': ('43464c', '2f3136', 6), 'g_felt1': ('664838', '4b3327', 6), 'g_felt2': ('57262b', '3c181c', 6), 'g_leather': ('6a3c1e', '3e2110', 14), 'g_clay': ('a85a39', '7d3f28', 24)}
for _k, (_n, _b) in enumerate((('g_cabbage', '7f9a5c'), ('g_potato', '9a7a4c'), ('g_apple', 'a43225'), ('g_onion', 'b0713a'))): PRINT[_n] = (1536 + _k * 128, 1136, 124, 250, 'plain', _no, _b)
del PRINT['g_corks']
WINDOWS = ('d_grocer', 'd_hats', 'd_saddler')              # the three shop fronts of the house kit: their panes are 64, 58 and 42 wide, 69 high
for _k, _n in enumerate(WINDOWS): PRINT[_n] = (_k * 682 + 1, 1390, 680, 498, 'glass', _no, '20201c')


def front_board(name, k, base, ink, words, font, size, line, sub, shade, icon):
    def f(c):
        W, H = c.w, c.h; c.box(6, 6, W - 6, H - 6, None, 4, line, 2.5); c.text(W / 2, H * .42, words, font, size, ink, W - 190, shade=shade, track=2); c.text(W / 2, H * .80, sub, 'futc', 25, line, W - 170, track=1.5); [icon(c, x, H * .5, 34, line, base) for x in (52, W - 52)]
    PRINT[name] = (k * 682 + 1, 1892, 680, 152, 'wood', f, base)
front_board('fs_grocer', 0, '1f3a2c', 'ecdfb2', 'KOLONIALWAREN', 'bod', 66, 'cda956', 'E. BRANDIS  ·  KAFFEE  ·  FEINKOST', ('0b1711', 3), ic_cup)
front_board('fs_hats', 1, '5a1f22', 'eddcb2', 'Hüte & Mützen', 'coop', 66, 'd2b06a', 'PUTZMACHEREI  G. LINDNER', ('220a0c', 3), ic_hat)
front_board('fs_saddler', 2, '3a2a1c', 'e8ca8c', 'SATTLEREI', 'clar', 84, 'bd9150', 'F. KÖHLER  ·  SCHUHREPARATUR', ('140d07', 3), ic_shoe)


def norm_of(H, k=1.0): gx = np.gradient(H, axis=1) * k; gy = np.gradient(H, axis=0) * k; n = np.stack([-gx, gy, np.ones_like(H) * 3.0], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


def save(a, f): os.makedirs(os.path.dirname(f), exist_ok=True); Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1')).save(f)


def sheet(D, name, only=None):
    """all cells of one picture; each runs 4 pixels past its edge so that nothing of a neighbour shows from far away"""
    d = ADD + '/' + REL + '/tex/'; C, HH, R = np.full((N, N, 3), .35, 'f4'), np.zeros((N, N), 'f4'), np.full((N, N), .8, 'f4')
    for k, (n, (x, y, w, h, kind, f, base)) in enumerate(D.items()):
        c = Cell(w, h, base); f(c); a = c.arr()
        if n in WINDOWS and os.path.exists(OUT + '/dev/win_%s.png' % n): a = np.asarray(Image.open(OUT + '/dev/win_%s.png' % n).convert('RGB').resize((w, h), Image.LANCZOS), 'f4') / 255
        if n in SOLIDS: p, q, s = SOLIDS[n]; t = noise(h, w, s, k + 500, 4); t = t if n != 'g_marble' else step(.06, 0, np.abs(noise(h, w, s, k + 500, 4) - .5)) * .5; t = t if n in ('g_marble', 'g_granite', 'g_crust', 'g_flourcrust', 'g_apple') else .25 + .5 * t; a = np.array(hexc(p), 'f4') / 255 * (1 - t[..., None]) + np.array(hexc(q), 'f4') / 255 * t[..., None]
        a, H, r = wear(a, 'plain' if kind == 'stone' else kind, 40 + k * 11, 0 if n.startswith(('m_p', 'm_c', 'h')) else 1.0)
        if kind == 'stone' or n in ('g_glassgreen', 'g_glassbrown', 'g_tins', 'g_black'): r = r * .45
        g = 4; X = np.clip(np.arange(x - g, x + w + g), 0, N - 1); Y = np.clip(np.arange(y - g, y + h + g), 0, N - 1); IX = np.clip(np.arange(-g, w + g), 0, w - 1); IY = np.clip(np.arange(-g, h + g), 0, h - 1)
        for dst, src in ((C, a), (HH, H), (R, r)): dst[np.ix_(Y, X)] = src[np.ix_(IY, IX)]
    for n, (x, y, w, h, kind, f, base) in D.items(): assert 0 <= x and x + w <= N and y >= 0 and y + h <= N, (name, n)
    save(C, d + 'cf_shop_%s_color.png' % name); save(norm_of(HH, 1.0), d + 'cf_shop_%s_normal.png' % name); save(R, d + 'cf_shop_%s_rough.png' % name); print('sheet', name, len(D), 'cells', flush=True)


def paintsheet():
    """the ink in the colour picture (spread out past its letters), what is left of it in the mask: old paint, thin and flaked"""
    d = ADD + '/' + REL + '/tex/'; C, M = np.full((N, N, 3), .3, 'f4'), np.zeros((N, N), 'f4')
    from PIL import ImageFilter
    for k, (n, (x, y, w, h, kind, f, base)) in enumerate(PAINT.items()):
        c = Cell(w, h, 'ff00ff'); f(c); a = c.arr(); t = np.linalg.norm(a - np.array((1, 0, 1), 'f4'), axis=-1); m = step(.12, .75, t); hard = m > .97; col = np.where(hard[..., None], a, 0); s = hard.astype('f4')
        blur = lambda q, r: np.asarray(Image.fromarray((np.clip(q, 0, 1) * 255).astype('u1')).filter(ImageFilter.GaussianBlur(r)), 'f4') / 255
        num, den = sum(blur(col, r) * g for r, g in ((2, 1), (8, .05), (40, .004))), sum(blur(s, r) * g for r, g in ((2, 1), (8, .05), (40, .004))); col = np.where(hard[..., None], a, num / np.maximum(den, 1e-5)[..., None]); n1, n2 = noise(h, w, 46, 700 + k), noise(h, w, 7, 720 + k, 3)
        glass = n.startswith('v_'); keep = 1 - (.35 if glass else 1.0) * step(.66, .74, n2 * .6 + n1 * .4); m = m * keep * (.92 if glass else .62 + .25 * n1); C[y:y + h, x:x + w] = np.clip(col, .02, .95) * (.94 + .12 * n1[..., None]); M[y:y + h, x:x + w] = m; M[y, x:x + w] = 0; M[y + h - 1, x:x + w] = 0; M[y:y + h, x] = 0; M[y:y + h, x + w - 1] = 0
    save(C, d + 'cf_shop_paint_color.png'); save(M, d + 'cf_shop_paint_mask.png'); print('sheet paint', len(PAINT), 'cells', flush=True)


def materials():
    d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); w = lambda n, s: open('%s/%s.vmat' % (d, n), 'w', newline='\n').write(s)
    for n, snd in (('sign', 'metal'), ('print', 'cardboard')):
        w('cf_shop_' + n, '// AI-generated (Claude) for skink52: tools/make_shops.py\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\n\tF_SPECULAR 1\n\tTextureColor "%s/tex/cf_shop_%s_color.png"\n\tTextureNormal "%s/tex/cf_shop_%s_normal.png"\n\tTextureRoughness "%s/tex/cf_shop_%s_rough.png"\n\tTextureAmbientOcclusion "materials/default/default_ao.tga"\n\tg_flMetalness "0.000"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tg_flModelTintAmount "1.000"\n\tg_bFogEnabled "1"\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "%s"\n\t}\n}\n' % (REL, n, REL, n, REL, n, snd))
    w('cf_shop_paint', '// AI-generated (Claude) for skink52: tools/make_shops.py, form of tools/gen/ground_own.py overlay()\nLayer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 1\n\tF_LIT 1\n\tg_flModelTintAmount "1.000"\n\tg_fTextureColorBrightness "1.000"\n\tg_fTextureColorContrast "1.000"\n\tg_fTextureColorSaturation "1.000"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tTextureColor "%s/tex/cf_shop_paint_color.png"\n\tg_bFogEnabled "1"\n\tg_nTextureAddressModeU "0"\n\tg_nTextureAddressModeV "0"\n\tg_flOpacityScale "1.000"\n\tTextureTranslucency "%s/tex/cf_shop_paint_mask.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "materials/default/default_rough.tga"\n\tTextureMetalness "materials/default/default_metal.tga"\n}\n' % (REL, REL))


# ================================================================ the mesh: make_props.py's, with the cells of both pictures as charts
def charts():
    q = {k: tuple(v) for k, v in json.load(open(MP.OUT + '/charts.json')).items()}
    for D, s in ((SIGN, 'sign'), (PRINT, 'print')): q.update({n: (s, x, y, w, h) for n, (x, y, w, h, *_) in D.items()})
    return q


class Mesh(MP.Mesh):
    """x = away from the wall, y = to the right as one looks at the wall, z up"""
    def quads(self, G, U, ch, ang=40.0, flip=None, N=None):
        """unless told which side is out, a patch that closes on itself (a bar, a roll, a hoop) always shows its outside, whichever way its points run"""
        G = np.asarray(G, float); auto = flip is None; flip = bool(flip)
        if auto and min(G.shape[:2]) > 1 and (np.allclose(G[:, 0], G[:, -1], atol=1e-3) or np.allclose(G[0], G[-1], atol=1e-3)):
            a, b, c, d = G[:-1, :-1], G[1:, :-1], G[1:, 1:], G[:-1, 1:]; V = np.cross(c - a, d - b).reshape(-1, 3); M_ = ((a + b + c + d) / 4).reshape(-1, 3); w = np.linalg.norm(V, axis=1); m = (M_ * w[:, None]).sum(0) / max(w.sum(), 1e-9); flip = bool(((M_ - m) * V).sum() < 0)
        MP.Mesh.quads(self, G, U, ch, ang, flip, N)

    def pic(self, ch, y0, y1, z0, z1, x, part=(0, 0, 1, 1), face=1, R=None, at=(0, 0, 0), bow=0.0):
        """a picture upright on x, seen from +x (face -1: from behind); part = share of it (left, top, right, bottom)"""
        a, b, c, d = part; e = .004; a, b, c, d = a + e, b + e, c - e, d - e; n = (3 if bow and self.q == 0 else 1); t = np.linspace(0, 1, n + 1); Y = (y0 + (y1 - y0) * t) if face > 0 else (y1 + (y0 - y1) * t); X = x + face * bow * (1 - (2 * t - 1) ** 2)
        G = np.stack([np.stack([X, Y, np.full(n + 1, z)], -1) for z in (z0, z1)]); U = np.stack([np.stack([a + (c - a) * t, np.full(n + 1, v)], -1) for v in (d, b)]); G = (G if R is None else G @ np.asarray(R).T) + np.array(at, float); self.quads(G, U, ch, 60, flip=True)

    def bx(self, x0, x1, y0, y1, z0, z1, ch, end=None, skip='', bev=0.0, R=None, at=(0, 0, 0), long='y', ppu=MP.PPU):
        """a box by its limits; the grain runs along `long`. skip = letters of sides left out, of the finished box: x X y Y z Z"""
        lo, hi = np.array((x0, y0, z0), float), np.array((x1, y1, z1), float); c, s = (lo + hi) / 2, hi - lo; T = {'x': np.eye(3), 'y': np.array(((0, -1, 0), (1, 0, 0), (0, 0, 1.0))), 'z': np.array(((0, 0, -1), (0, 1, 0), (1, 0, 0.0)))}[long]; size = np.abs(T.T @ s); sk = ''
        for k in skip:
            v = np.zeros(3); v['xyz'.index(k.lower())] = 1 if k.isupper() else -1; w = T.T @ v; i = int(np.abs(w).argmax()); sk += 'xyz'[i].upper() if w[i] > 0 else 'xyz'[i]
        R = np.eye(3) if R is None else np.asarray(R); MP.Mesh.box(self, R @ c + np.array(at, float), size, ch, end or ch, R @ T, bev, sk, ppu=ppu)

    def bar(self, pts, r, ch='iron', n=6, caps=(1, 1)):
        """round iron along a line of points"""
        pts = [np.array(p, float) for p in pts]; pts = pts if self.q == 0 else pts[::2] + ([pts[-1]] if len(pts) % 2 == 0 else []) if self.q == 1 else [pts[0], pts[len(pts) // 2], pts[-1]] if len(pts) > 2 else pts; r = r if np.ndim(r) == 0 else r[0]
        d = [MP.unit(b - a) for a, b in zip(pts, pts[1:])]; T = [d[0]] + [MP.unit(a + b + 1e-6) for a, b in zip(d, d[1:])] + [d[-1]]; m = n if self.q == 0 else max(4, n - 2) if self.q == 1 else 3; t = np.linspace(0, 2 * math.pi, m + 1); G = []; ref = np.array((0, 0, 1.0)) if abs(d[0][2]) < .9 else np.array((1.0, 0, 0)); a = MP.unit(np.cross(T[0], ref))
        for p, u in zip(pts, T): a = MP.unit(a - u * (a @ u)); b = np.cross(u, a); G.append(p + r * (np.cos(t)[:, None] * a + np.sin(t)[:, None] * b))
        G = np.array(G); L = np.concatenate([[0], np.cumsum([np.linalg.norm(b - a) for a, b in zip(pts, pts[1:])])]); U = np.stack(np.broadcast_arrays((.05 + .9 * (L / max(L[-1], 40)))[:, None], (.05 + .4 * np.abs(np.linspace(-1, 1, m + 1)))[None]), -1); self.quads(G, U, ch, 75)

    def ball(self, c, r, ch, n=9, sq=(1, 1, 1), half=False, seed=0):
        """a loaf, a head of cabbage, a potato"""
        n = max(4, int(n * (1, .6, .42)[self.q])); m = max(2, n // 2 + (0 if self.q else 1)); t = np.linspace(0, 2 * math.pi, n + 1); v = np.linspace(-math.pi / 2 if not half else -.15, math.pi / 2, m + 1); f = MP.rng(seed + 3).uniform(0, 6.28, 2); w = 1 + .07 * np.sin(3 * t + f[0]) + .05 * np.sin(2 * t + f[1])
        G = np.stack([np.cos(v)[:, None] * np.cos(t) * w * sq[0], np.cos(v)[:, None] * np.sin(t) * w * sq[1], np.repeat(np.sin(v)[:, None], n + 1, 1) * sq[2]], -1) * r + np.array(c, float); U = np.stack(np.broadcast_arrays((.02 + .96 * np.abs(np.linspace(-1, 1, n + 1)))[None], np.linspace(.98, .02, m + 1)[:, None]), -1); self.quads(G, U, ch, 80, flip=True)

    def lat(self, prof, ch, n=14, at=(0, 0, 0), R=None, ang=45.0):
        """turned about z, prof [(radius, height)] from the foot up, the whole picture round it once"""
        n = max(5, int(n * (1, .6, .42)[self.q])); t = np.linspace(0, 2 * math.pi, n + 1); q = np.array(prof, float); G = np.stack([q[:, :1] * np.cos(t), q[:, :1] * np.sin(t), np.repeat(q[:, 1:], n + 1, 1)], -1); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); U = np.stack(np.broadcast_arrays((.01 + .98 * (np.linspace(0, 1, n + 1)))[None], (.98 - .96 * l / l[-1])[:, None]), -1)
        self.quads(G @ (np.eye(3) if R is None else np.asarray(R)).T + np.array(at, float), U, ch, ang, flip=True)


def mesh(name, q): Mesh.CH = Mesh.CH or charts(); m = Mesh(q, sum(map(ord, name)) + 7); MODELS[name][0](m); return m


# ================================================================ pictures on the graphics card: for the shop windows and for looking at the models
def gl_draw(tris, eye, target, fov=40.0, size=(1000, 700), sun=(.5, .35, .8), sky=(.62, .66, .72), warm=(1.0, .95, .88), power=1.0, back=(.47, .50, .54), snowc=(.86, .89, .94), ss=2, gamma=1.0):
    """tris = [(P, N, U, S)] as Mesh.done() gives them. Sun with a shadow picture, sky from above"""
    import moderngl
    X = moderngl.create_standalone_context(); X.enable(moderngl.DEPTH_TEST); W, H = size[0] * ss, size[1] * ss
    P, NN, U, S = (np.concatenate([t[i] for t in tris]) for i in range(4)); lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2
    def look(e, t, up=(0, 0, 1)): f = MP.unit(np.array(t, float) - e); s = MP.unit(np.cross(f, up)); u = np.cross(s, f); m = np.eye(4); m[0, :3], m[1, :3], m[2, :3] = s, u, -f; m[:3, 3] = -m[:3, :3] @ np.array(e, float); return m
    n_, f_ = 1.0, 4000.0; k = 1 / math.tan(math.radians(fov) / 2); PR = np.array(((k / (W / H), 0, 0, 0), (0, k, 0, 0), (0, 0, (f_ + n_) / (n_ - f_), 2 * f_ * n_ / (n_ - f_)), (0, 0, -1, 0))); VP = PR @ look(np.array(eye, float), target); s_ = MP.unit(np.array(sun, float)); O = np.diag((1 / r, 1 / r, -1 / (2 * r), 1.0)); LV = O @ look(c + s_ * r, c, (0, 1, .01))
    vs = '#version 330\nin vec3 p;in vec3 n;in vec2 u;uniform mat4 M;uniform mat4 L;out vec3 N;out vec2 T;out vec4 Q;out vec3 W;void main(){gl_Position=M*vec4(p,1);N=n;T=u;Q=L*vec4(p,1);W=p;}'
    fs = '''#version 330
    in vec3 N;in vec2 T;in vec4 Q;in vec3 W;out vec4 o;uniform sampler2D t;uniform sampler2D d;uniform vec3 sun,sky,warm,snowc,eye;uniform float power;uniform int snow,rep;
    void main(){vec3 n=normalize(N);vec3 c=snow==1?snowc:pow(texture(t,rep==1?fract(T):T).rgb,vec3(2.2));vec3 q=Q.xyz*.5+.5;float s=0;for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)s+=q.z-.004>texture(d,q.xy+vec2(i,j)/2048.).r?0.:1.;s/=9.;float l=max(dot(n,sun),0.)*s;
    vec3 h=normalize(sun+normalize(eye-W));o=vec4(pow(c*(sky*(.42+.38*n.z)+warm*l*power)+.05*s*pow(max(dot(n,h),0.),24.),vec3(1./2.2)),1);}'''
    pr = X.program(vertex_shader=vs, fragment_shader=fs); ps = X.program(vertex_shader='#version 330\nin vec3 p;uniform mat4 M;void main(){gl_Position=M*vec4(p,1);}', fragment_shader='#version 330\nvoid main(){}'); D = X.depth_texture((2048, 2048)); D.compare_func = ''; fb = X.framebuffer(depth_attachment=D); fb.use(); fb.clear(depth=1.0); ps['M'].write(LV.T.astype('f4').tobytes()); vao = X.vertex_array(ps, [(X.buffer(P.reshape(-1, 3).astype('f4').tobytes()), '3f', 'p')]); X.enable(moderngl.POLYGON_OFFSET_FILL) if hasattr(moderngl, 'POLYGON_OFFSET_FILL') else None; vao.render()
    out = X.framebuffer([X.renderbuffer((W, H), 4)], X.depth_renderbuffer((W, H))); out.use(); out.clear(*back, 1.0, depth=1.0); X.enable(moderngl.CULL_FACE); pr['M'].write(VP.T.astype('f4').tobytes()); pr['L'].write(LV.T.astype('f4').tobytes()); D.use(1)
    for a, v in (('d', 1), ('t', 0), ('sun', tuple(s_)), ('sky', sky), ('warm', warm), ('snowc', snowc), ('eye', tuple(eye)), ('power', power)):
        if a in pr: pr[a] = v
    for s in sorted(set(S)):
        k = S == s; f = {'sign': ADD + '/' + REL + '/tex/cf_shop_sign_color.png', 'print': ADD + '/' + REL + '/tex/cf_shop_print_color.png'}.get(s, MP.ADD + '/' + MP.REL + '/tex/cf_out_%s_color.png' % s); pr['snow'] = int(s == 'snow'); pr['rep'] = int(s in ('wood', 'soft', 'hard'))
        if s != 'snow': im = Image.open(f).convert('RGB').resize((2048, 2048)); tx = X.texture(im.size, 3, im.tobytes()); tx.build_mipmaps(); tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); tx.anisotropy = 8; tx.use(0)
        X.vertex_array(pr, [(X.buffer(np.concatenate([P[k].reshape(-1, 3), NN[k].reshape(-1, 3), U[k].reshape(-1, 2)], 1).astype('f4').tobytes()), '3f 3f 2f', 'p', 'n', 'u')]).render()
    im = Image.frombytes('RGB', (W, H), out.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).resize(size, Image.LANCZOS); X.release(); return im


# ================================================================ the models. Things on a wall have their origin on the wall, in the middle of their foot or of their own height as said; things on the ground stand on z 0
MODELS = {}                                                 # name: (builder, surface)
GREY = ('board0', 'board1', 'board2', 'board3')


def model(name, surface='wood'):
    def take(f): MODELS[name] = (f, surface); return f
    return take


def snowline(M, x0, x1, y0, y1, z, t=2.0):
    """snow on a narrow top"""
    M.snow(((x0 + x1) / 2, (y0 + y1) / 2, z), x1 - x0, y1 - y0, t, over=.25)


def roofed(M, y0, y1, z, d=9.0, drop=3.0, ch='board1'):
    """a little sloping board over a case, its snow on it"""
    a = math.atan2(drop, d); R = np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a)))); M.bx(0, d / math.cos(a), y0, y1, 0, 1.1, ch, 'plankend', bev=.2, R=R, at=(.1, 0, z + drop)); M.snow((d / 2 + .1, (y0 + y1) / 2, z + drop / 2 + 1.0), d / math.cos(a), y1 - y0, 2.2, R=R)


# ---- boards over the shops: 128 long, 11.6 high; origin in the middle of the board
def fascia_model(name, w=128.0):
    def f(M):
        h = w * 92 / 1016 / 2; e = w / 2
        if M.q == 2: M.pic(name, -e, e, -h, h, 1.6); M.bx(.2, 1.55, -e, e, -h, h, 'board1', skip='xX'); return
        M.pic(name, -e + .9, e - .9, -h + .8, h - .8, 1.5, (.007, .08, .993, .92)); fr = 'iron' if name in ('f_garage', 'f_fuel', 'f_goods', 'f_smith') else 'board1'
        M.bx(.2, 1.5, -e + .8, e - .8, -h + .7, h - .7, 'board1', skip='X')
        for z0, z1 in ((-h - .4, -h + .9), (h - .9, h + .4)): M.bx(.2, 2.2, -e, e, z0, z1, fr, bev=.25)
        for y0, y1 in ((-e - .3, -e + 1.0), (e - 1.0, e + .3)): M.bx(.2, 2.1, y0, y1, -h - .4, h + .4, fr, long='z', bev=.25)
        M.bx(.2, 3.2, -e - .8, e + .8, h + .4, h + 1.2, fr, bev=.2); snowline(M, .2, 3.2, -e, e, h + 1.1, 1.4)
        if M.q == 0: [M.bx(.0, 1.0, y - 1, y + 1, h + .2, h + 3.0, 'iron', skip='x', long='z') for y in (-e * .7, 0, e * .7)]; M.hbox(0, 2.2, -e, e, -h, h)
    return f
for _n in SIGN:
    if _n.startswith('f_'): MODELS['b' + _n[1:]] = (fascia_model(_n), 'wood')


# ---- enamel plates: bent a little outward, on two screws; origin in the middle
def plate_model(name, w, h, bow=.5):
    def f(M):
        M.pic(name, -w / 2, w / 2, -h / 2, h / 2, .35, (0, 0, 1, 1), bow=bow)
        if M.q == 0: M.bx(.0, .34, -w / 2, w / 2, -h / 2, h / 2, 'iron', skip='xX'); [M.lat([(.55, 0), (.45, .3), (0, .42)], 'iron', 7, at=(.35 + (bow if h > w * .8 else .08), y, z), R=((0, 0, 1), (0, 1, 0), (-1, 0, 0))) for y, z in (((0, h / 2 - .9), (0, -h / 2 + .9)) if h > w * .8 else ((-w / 2 + .7, 0), (w / 2 - .7, 0)))]; M.hbox(0, 1.0, -w / 2, w / 2, -h / 2, h / 2)
        elif M.q == 1: M.bx(.0, .34, -w / 2, w / 2, -h / 2, h / 2, 'iron', skip='xX')
    return f
for _n in SIGN:
    if _n.startswith('e_'): MODELS['ad' + _n[1:]] = (plate_model(_n, 24, 36), 'metal')
    if _n[0] == 'h' and _n[1:].isdigit(): MODELS['hours' + _n[1:]] = (plate_model(_n, 15.7, 10.9, .2), 'metal')
MODELS['stone_samples'] = (plate_model('g_samples', 30, 30, 0.0), 'wood')


# ---- signs that hang out over the street from wrought iron; origin on the wall at the height of the arm
def arm(M, L=30.0):
    """a wrought arm: bar, brace, scrolls"""
    M.bx(0, .8, -1.6, 1.6, -15, 4, 'iron', long='z', skip='x'); M.bar([(.6, 0, 0), (L, 0, 0)], .62); M.ball((L + .9, 0, 0), 1.2, 'gold', 8)
    if M.q == 2: M.bar([(.6, 0, -13), (L * .6, 0, -.4)], .5); return
    t = np.linspace(0, 1, 9); M.bar([(.6 + (L * .72) * k ** 1.1, 0, -13.5 + 13.1 * math.sin(k * math.pi / 2)) for k in t], .45)
    sp = lambda cx, cz, r, a0, turns, s=1: [(cx + s * r * (1 - .72 * k) * math.cos(a0 + turns * 2 * math.pi * k), 0, cz + r * (1 - .72 * k) * math.sin(a0 + turns * 2 * math.pi * k)) for k in np.linspace(0, 1, 15 if M.q == 0 else 8)]
    M.bar(sp(5.6, -4.8, 4.4, math.pi / 2, 1.15), .34); M.bar(sp(13.6, -2.9, 2.6, math.pi / 2, 1.1, -1), .3); M.bar(sp(5.0, 4.6, 4.2, -math.pi / 2, 1.2), .34); M.bar(sp(13.0, 3.0, 2.7, -math.pi / 2, 1.1, -1), .3); M.bar([(L - 5, 0, .4), (L - 3, 0, 3.4), (L, 0, 4.6), (L + 2.6, 0, 3.2)], .3)


def shield(name, L=31.0, r=9.5):
    def f(M):
        arm(M, L); c = L - r - 2.0; n = (22, 14, 8)[M.q]; t = np.linspace(0, 2 * math.pi, n + 1); s, x, y, w, h = M.CH[name]
        for g in (-1, 1):                                    # both faces: the street is walked from both ends
            G = np.stack([np.stack([c + k * r * 1.03 * np.cos(t), np.full(n + 1, g * .45), -4.2 - r + k * r * 1.03 * np.sin(t)], -1) for k in (0.0, 1.0)]); U = np.stack([np.stack([.5 - g * .482 * k * np.cos(t), .5 - .482 * k * np.sin(t)], -1) for k in (0, 1)]); M.quads(G, U, name, 40, flip=g > 0)
        if M.q < 2: G = np.stack([np.stack([c + r * 1.03 * np.cos(t), np.full(n + 1, y_), -4.2 - r + r * 1.03 * np.sin(t)], -1) for y_ in (-.7, .7)]); M.quads(G, np.stack([np.stack([t / 7, np.full(n + 1, v)], -1) for v in (.1, .2)]), 'iron', 60); [M.bar([(c + d, 0, 0), (c + d * .9, 0, -4.4 - .6)], .22, n=4) for d in (-4, 4)]
        M.snowbar((1.5, 0, .3), (L - 1, 0, .3), .7, 1.0) if M.q == 0 else None
        if M.q == 0: M.hbox(0, L, -1, 1, -4.2 - 2 * r, 1)
    return f
for _n, _s in (('hang_hat', 'm_hat'), ('hang_boot', 'm_boot'), ('hang_cup', 'm_cup')): MODELS[_n] = (shield(_s), 'metal')


@model('hang_phone', 'metal')
def _(M):
    """a plate that stands off the wall, seen along the street"""
    for g in (-1, 1): M.pic('m_phone', 1.0, 13.0, -8, 8, .4, R=np.array(((0, -g, 0), (g, 0, 0), (0, 0, 1.0))), at=(14 if g > 0 else 0, 0, 0))
    M.bx(0, 13.5, -.3, .3, -8.2, 8.2, 'iron'); M.bx(0, .7, -2, 2, -7, 7, 'iron', skip='x') if M.q < 2 else None
    if M.q == 0: M.snowbar((1, 0, 8.1), (13, 0, 8.1), .7, 1.0); M.hbox(0, 14, -1, 1, -8, 8)


# ---- a rolled awning in its box; origin on the wall, middle, underside. 100 long
@model('awning', 'cloth')
def _(M):
    e = 50; M.bx(0, 6.5, -e, e, 9.2, 10.4, 'board2', bev=.2); M.bx(0, 1.0, -e, e, 1.5, 9.2, 'board1', skip='x'); [M.bx(0, 6.5, y0, y1, 1.5, 9.2, 'board1', skip='x', long='z') for y0, y1 in ((-e - .8, -e + .4), (e - .4, e + .8))]
    M.tube((3.6, -e + .5, 5.4), (3.6, e - .5, 5.4), 3.1, n=12, side='tarp', cap='tarp', wob=.05, rep=1); [M.bar([(1, y, 1.8), (4.4, y * .97, -9.5), (6.0, y * .94, 2.8)], .42) for y in (-e + 3, e - 3)]
    n = (26, 13, 4)[M.q]; y = np.linspace(-e + .6, e - .6, n + 1); G = np.stack([np.stack([np.full(n + 1, 6.75 + dx), y, np.full(n + 1, z) + (.5 * np.abs(np.sin(y * .32)) if z < 0 else 0)], -1) for z, dx in ((-1.8, .3), (4.6, 0))]); U = np.stack([np.stack([.05 + .9 * (y + e) / 100, np.full(n + 1, v)], -1) for v in (.6, .5)]); M.quads(G, U, 'tarp', 50, flip=True); M.quads(G - (.12, 0, 0), U, 'tarp', 50)
    snowline(M, 0, 6.5, -e, e, 10.3, 2.6)
    if M.q == 0: M.bar([(5.6, e - 6, 2.0), (6.2, e - 6, -16), (8.0, e - 6, -17.5)], .35); M.hbox(0, 7, -e, e, -2, 11)


# ---- cases and boxes on walls: origin on the wall, middle of the foot
def case(M, w, h, d, ch, papers, roof=True, wood='board2'):
    e = w / 2
    if M.q == 2: M.bx(0, d, -e, e, 0, h, wood, skip='x')
    else: [M.bx(0, d, y0, y1, z0, z1, wood, skip='x', long=lg) for y0, y1, z0, z1, lg in ((-e, -e + .8, 0, h, 'z'), (e - .8, e, 0, h, 'z'), (-e + .8, e - .8, 0, .8, 'y'), (-e + .8, e - .8, h - .8, h, 'y'))]
    if M.q == 2: M.pic(papers[0][0], -e + 1, e - 1, 1, h - 1, d + .05); return
    M.bx(.2, .9, -e + .6, e - .6, .6, h - .6, ch, skip='x')
    for y0, y1, z0, z1, lg in ((-e, -e + 1.6, 0, h, 'z'), (e - 1.6, e, 0, h, 'z'), (-e + 1.6, e - 1.6, 0, 1.6, 'y'), (-e + 1.6, e - 1.6, h - 1.6, h, 'y')): M.bx(d - .9, d + .3, y0, y1, z0, z1, wood, long=lg, bev=.2)
    for k, (n, y, z, pw, ph) in enumerate(papers): M.pic(n, y - pw / 2, y + pw / 2, z, z + ph, 1.05 + .04 * k, bow=0)
    if roof: roofed(M, -e - 2, e + 2, h, d + 4.5, 2.6)
    M.bx(0, d + .5, -1.2, 1.2, h / 2 - 1, h / 2 + 1, 'gold') if False else None


@model('menubox')
def _(M): case(M, 27, 34, 3.6, 'g_red', (('p_menu', 0, 1.8, 22.2, 30.4),)); M.q == 0 and M.hbox(0, 5, -14, 14, 0, 36)
@model('timetable')
def _(M): case(M, 28, 36, 3.6, 'g_white', (('p_bus', 0, 1.9, 23.2, 32.0),)); M.q == 0 and M.hbox(0, 5, -14, 14, 0, 38)


@model('townboard')
def _(M):
    """the notice board of the town: 82 wide, on two posts of its own against a wall or free; origin on the ground"""
    for y in (-42, 42): M.bx(1, 5, y - 2, y + 2, -10, 92, 'beam1', long='z', bev=.3); M.lathe([(2.6, 0), (2.2, 1.6), (0, 3.4)], 6, 'black', at=(3, y, 92)) if M.q == 0 else None
    M.bx(2.2, 3.6, -40, 40, 34, 84, 'g_felt1', skip='') ; b = 5 if M.q == 0 else 2
    if M.q < 2: [M.bx(1.2, 2.2, -40, 40, 34 + k * 50 / b, 34 + (k + 1) * 50 / b - .3, GREY[k % 4], skip='X') for k in range(b)]
    for y0, y1, z0, z1, lg in ((-40, 40, 32, 35, 'y'), (-40, 40, 83, 86, 'y')): M.bx(1.4, 5.0, y0, y1, z0, z1, 'board0', long=lg, bev=.25)
    P = (('p_notice', -27, 45, 23, 32), ('p_curfew', -3, 48, 23, 32), ('p_coal', 21, 46.5, 21, 29), ('p_choir', 32.5, 36.6, 12, 16.5), ('p_cat', 5, 35.6, 9, 12.4), ('p_hiring', -32, 35.6, 8, 9), ('p_match', 21, 36.0, 7, 9.6), ('k1', -10, 37.5, 14, 4.4))
    for k, (n, y, z, w, h) in enumerate(P[:3] if M.q == 2 else P): M.pic(n, y - w / 2, y + w / 2, z, z + h, 3.72 + k * .05, bow=.25 if k < 3 else 0)
    roofed(M, -47, 47, 86, 11, 4.5, 'board3'); M.snow((3, 0, 0), 13, 92, 3.0, lip=2.4) if M.q < 2 else None
    if M.q == 0: M.hbox(1, 5, -42, 42, 0, 92)


@model('letterbox', 'metal')
def _(M):
    """origin on the wall, middle, underside"""
    e = 9.5; M.bx(0, 10, -e, e, 0, 25, 'steelyellow', skip='xX', bev=.5); M.pic('m_post', -e + .4, e - .4, 6.4, 24.8, 10.02, (.02, .02, .98, .98)); M.pic('m_posth', -e + 1.6, e - 1.6, .8, 6.2, 10.08, (.01, .01, .99, .99)); M.pic('steelyellow', -e + .4, e - .4, .1, 6.5, 10.0)
    if M.q == 2: return
    M.bx(0, 12.5, -e - .9, e + .9, 25, 26.4, 'steelyellow', bev=.4); M.bx(10, 11.8, -7, 7, 20.6, 22.6, 'black', skip='x', bev=.15); snowline(M, 0, 12.5, -e - .9, e + .9, 26.3, 3.0)
    if M.q == 0: M.hbox(0, 11, -e, e, 0, 27)


@model('cigarettes', 'metal')
def _(M):
    e = 13; M.bx(0, 8.5, -e, e, 0, 36, 'steelcream', skip='xX', bev=.4, long='z'); M.pic('m_cig', -e + .3, e - .3, .4, 35.7, 8.52, (.01, .01, .99, .99))
    if M.q == 2: return
    M.bx(0, 10, -e - .7, e + .7, 36, 37.2, 'steelcream', bev=.3); snowline(M, 0, 10, -e - .7, e + .7, 37.1, 2.6); M.bx(8.5, 10.0, -e + 1.4, e - 9, 6.6, 9.8, 'steelgrey', skip='x', bev=.2); [M.bx(8.5, 9.6, -e + 1.6 + k * 3.98, -e + 4.4 + k * 3.98, 14.6, 16.6, 'steelgrey', skip='x') for k in range(6)]
    if M.q == 0: M.hbox(0, 9, -e, e, 0, 37)


# ---- on the ground
def aboard(ch):
    def f(M):
        a = math.radians(13); w, h = 11.5, 40.0
        for g in (1, -1):
            R = np.array(((math.cos(a) * g, 0, -math.sin(a) * g), (0, g, 0), (math.sin(a), 0, math.cos(a)))); at = (g * (math.sin(a) * h + .7), 0, .3)
            M.bx(-1.1, 0, -w + 1, w - 1, 3.5, h - 1.5, 'board1', skip='X' if M.q < 2 else 'xX', R=R, at=at); M.pic(ch, -w + 1.4, w - 1.4, 4.4, h - 2.0, .06, R=R, at=at)
            if M.q < 2: [M.bx(-1.2, .5, y0, y1, z0, z1, 'board2', long=lg, bev=.15, R=R, at=at) for y0, y1, z0, z1, lg in ((-w, -w + 1.6, 0, h, 'z'), (w - 1.6, w, 0, h, 'z'), (-w + 1.6, w - 1.6, h - 2, h - .2, 'y'), (-w + 1.6, w - 1.6, 3.4, 5.0, 'y'))]
        M.snow((0, 0, h * math.cos(a) - .6), 3.2, 22, 1.6, over=.2)
        if M.q == 0: M.rope([(-6.6, w - 1, 9), (0, w - 1, 6.8), (6.6, w - 1, 9)], .22); M.hbox(-9, 9, -w, w, 0, 38)
    return f
for _n, _c in (('chalk_bread', 'c_bread'), ('chalk_inn', 'c_inn'), ('chalk_grocer', 'c_grocer'), ('chalk_smith', 'c_smith')): MODELS[_n] = (aboard(_c), 'wood')
MODELS['chalk_scales'] = (lambda M: (M.pic('c_scales', -9, 9, -14, 14, .9), M.bx(0, .85, -9.6, 9.6, -14.6, 14.6, 'board1', skip='xX' if M.q == 2 else 'x'), M.q == 0 and [M.bx(.3, 1.3, y0, y1, z0, z1, 'board2', long=lg, skip='x') for y0, y1, z0, z1, lg in ((-10, -8.8, -15, 15, 'z'), (8.8, 10, -15, 15, 'z'), (-8.8, 8.8, 13.8, 15, 'y'), (-8.8, 8.8, -15, -13.8, 'y'))], M.q == 0 and M.hbox(0, 1.3, -10, 10, -15, 15)), 'wood')


def slats(M, x, y, z, l, w, h, ch='board1', gap=3, hand=True):
    """an open crate: l along y, w along x"""
    for g in (-1, 1):
        for k in range(gap): z0 = z + .3 + k * h / gap; M.bx(x + g * w / 2 - .35, x + g * w / 2 + .35, y - l / 2, y + l / 2, z0, z0 + h / gap - .9, ch); M.bx(x - w / 2 + .35, x + w / 2 - .35, y + g * l / 2 - .35, y + g * l / 2 + .35, z0, z0 + h / gap - .9, ch, long='x')
    M.bx(x - w / 2, x + w / 2, y - l / 2, y + l / 2, z, z + .6, ch)
    if M.q == 0: [M.bx(x + a * (w / 2 - 1) - .5, x + a * (w / 2 - 1) + .5, y + b * (l / 2 - .9) - .5, y + b * (l / 2 - .9) + .5, z, z + h, 'board3', long='z') for a in (-1, 1) for b in (-1, 1)]


@model('beercrates')
def _(M):
    """three crates of empties and a keg beside them; the longer side along the wall"""
    for (x, y, z, full) in ((0, -11, 0, 1), (.6, -11.5, 11.6, 1), (0, 9, 0, 0)):
        if M.q == 2: M.bx(x - 6.5, x + 6.5, y - 9, y + 9, z, z + 10.5, 'board1'); continue
        slats(M, x, y, z, 18, 13, 10.5, 'board1' if z == 0 else 'board3')
        for i in range(5):
            for j in range(3):
                if not full or M.r.random() < .12 or M.q and (i + j) % 2: continue
                M.lat([(1.45, 0), (1.5, 6.6), (.55, 9.4), (.5, 11.3), (0, 11.3)] if M.q == 0 else [(1.45, 0), (1.45, 7), (.5, 11)], 'g_glassbrown' if (i * j) % 3 else 'g_glassgreen', 7, at=(x - 4 + j * 4, y - 6.8 + i * 3.4, z + .6))
    M.lat([(0, 0), (6.3, 0), (6.9, 2.4), (7.6, 9), (7.6, 12), (6.9, 18.6), (6.3, 21), (5.6, 21), (5.4, 20), (0, 20)], 'zinc', 16, at=(0, 27, 0)); M.snow((0, 27, 20.0), 9.6, 9.6, 2.0, over=0) if M.q < 2 else None; M.snow((0, 9, 10.0), 12, 17, 2.6, over=-.2) if M.q < 2 else None
    if M.q == 0: M.hbox(-7, 7, -21, 18, 0, 11); M.hbox(-7, 7, -21, -2, 11, 22); M.hbox(-7, 7, 20, 34, 0, 21)


@model('keg')
def _(M):
    """a wooden barrel lying on two wedges, bung upward; along y"""
    R = np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0.0))); r = 11.0; n = 16; M.lathe([(r * .80, -15), (r * .92, -9), (r, 0), (r * .92, 9), (r * .80, 15)], n, 'board2', at=(0, 0, r + 1.4), R=R, along=True)
    for g in (-1, 1): Q = np.array(((0, 0, 1), (g, 0, 0), (0, g, 0.0))).T; Q = np.stack([(1, 0, 0), np.cross((0, g, 0), (1, 0, 0)), (0, g, 0)], -1).astype(float); M.disc((0, g * 14.95, r + 1.4), r * .82, Q, 'end3', n)
    if M.q < 2:
        for y, k in ((-13, .86), (-7, .97), (7, .97), (13, .86)): M.lathe([(r * k + .16, y - .9), (r * k + .30, y), (r * k + .16, y + .9)], n, 'rust', at=(0, 0, r + 1.4), R=R)
        [M.bx(-9, 9, y - 1.5, y + 1.5, 0, 2.6, 'beam1', long='x', bev=.2) for y in (-9, 9)]; M.lat([(1.2, 0), (1.0, 1.4), (0, 1.5)], 'end1', 7, at=(0, 0, 2 * r + 1.2)); M.snowbar((0, -14, r + 1.4), (0, 14, r + 1.4), r * .96, 1.8, 44)
    if M.q == 0: M.hbox(-r, r, -15, 15, 0, 2 * r + 1.4)


@model('floursacks', 'sand')
def _(M):
    """on a low pallet before the baker's yard door: 5 sacks, along y"""
    [M.bx(-13, 13, -19 + k * 9.6, -11.4 + k * 9.6, 3.4, 4.6, GREY[k % 4], long='x') for k in range(4)] if M.q < 2 else M.bx(-13, 13, -19, 19, 0, 4.6, 'board1'); [M.bx(x - 1.5, x + 1.5, -19, 19, 0, 3.4, 'beam1') for x in (-11, 0, 11)] if M.q < 2 else None
    for k, (x, y, z, a, ch) in enumerate(((-6, -1, 4.5, 88, 'bag0'), (6.4, .6, 4.5, 93, 'bag1'), (-5.4, 1, 11.2, 86, 'bag2'), (6.2, -1, 11.2, 91, 'bag3'), (.6, .4, 17.6, 94, 'bag0'))): M.bag((x, y, z), 32, 13.6, 8.0, ch, a)
    M.snow((.6, .4, 24.4), 9.5, 26, 2.2, over=0) if M.q < 2 else None
    if M.q == 0: M.hbox(-13, 13, -18, 18, 0, 19)


def spoked(M, c, r, w=1.6, n=10, tyre='iron', wood='board2', yaw=0.0, lean=0.0):
    """a wooden wheel, axle along x before it is turned"""
    a, b = math.radians(yaw), math.radians(lean); R = np.array(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1))) @ np.array(((math.cos(b), 0, -math.sin(b)), (0, 1, 0), (math.sin(b), 0, math.cos(b)))); X = R @ np.array(((0, 0, 1), (0, 1, 0), (-1, 0, 0.0)))
    M.lat([(r - 1.7, -w / 2), (r - .2, -w / 2), (r - .2, w / 2), (r - 1.7, w / 2), (r - 1.7, -w / 2)], 'g_leather', 26, at=c, R=X, ang=30); M.lat([(r - .25, -w / 2 - .1), (r + .15, -w / 2 - .1), (r + .15, w / 2 + .1), (r - .25, w / 2 + .1)], tyre, 26, at=c, R=X, ang=30); M.lat([(0, -w * 1.5), (1.7, -w * 1.5), (2.2, -w * .5), (2.2, w * .5), (1.7, w * 1.5), (0, w * 1.5)], 'iron', 10, at=c, R=X)
    if M.q < 2: [M.bar([np.array(c) + X @ (1.8 * math.cos(t), 1.8 * math.sin(t), 0), np.array(c) + X @ ((r - 1.4) * math.cos(t), (r - 1.4) * math.sin(t), 0)], .55, 'g_leather', 5) for t in np.arange(n) * 2 * math.pi / n + .2]
    else: [M.bar([np.array(c) + X @ ((r - 1) * math.cos(t), (r - 1) * math.sin(t), 0), np.array(c) - X @ ((r - 1) * math.cos(t), (r - 1) * math.sin(t), 0)], .5, 'g_leather', 3) for t in (0, 1.05, 2.1)]


@model('breadcart')
def _(M):
    """the baker's delivery cart: a closed box on two wheels, handle bar resting on its legs; long along y"""
    M.bx(-12, 12, -21, 21, 15, 38, 'lack_g', skip='' if M.q == 2 else 'Xx', bev=.4)
    for x, g in ((12, 1), (-12, -1)):
        if M.q < 2: M.bx(min(x, x - g * .1), max(x, x - g * .1), -21, 21, 15, 38, 'lack_g', skip='xX'); M.pic('lack_g', -20.8, 20.8, 15.2, 37.8, x, (0, 0, .9, .9), face=g); M.pic('f_baker', -17, 17, 25.4, 28.6, x + g * .12, (.2, .1, .8, .62), face=g); [M.bx(x - .2 if g > 0 else x - .7, x + .7 if g > 0 else x + .2, y0, y1, z0, z1, 'gold', long=lg) for y0, y1, z0, z1, lg in ((-20.6, 20.6, 36.2, 37, 'y'), (-20.6, 20.6, 16, 16.8, 'y'))]
    M.bx(-13, 13, -22, 22, 38, 39.4, 'lack_g', bev=.4); M.snow((0, 0, 39.3), 25, 43, 3.4)
    [spoked(M, (x, 2, 11.2), 11.0, 1.4) for x in (-15.2, 15.2)]; M.bar([(-15, 2, 11.2), (15, 2, 11.2)], .8); [M.bx(x - 1, x + 1, -20, 20, 12.6, 15, 'beam1') for x in (-9, 9)]
    if M.q < 2: M.bar([(-9, 20, 14), (-9, 30, 20), (-9, 40, 25), (9, 40, 25), (9, 30, 20), (9, 20, 14)], .7); [M.bx(x - .8, x + .8, -18, -16.4, 0, 13, 'beam1', long='z') for x in (-9, 9)]; [M.bx(x - .8, x + .8, 17, 18.6, 0, 13, 'beam1', long='z') for x in (-9, 9)]
    if M.q == 0: M.hbox(-13, 13, -22, 22, 10, 40); M.hbox(-15, 15, -9, 13, 0, 22)


@model('column', 'concrete')
def _(M):
    """the poster column on the market: 52 across, 134 high with its cap"""
    r = 26.0; n = 28; M.lathe([(r + 5, -8), (r + 5, 5), (r + 2.6, 7.5), (r + .3, 8.5)], n, 'concrete'); M.lathe([(r, 8), (r, 112)], n, 'concrete'); M.lathe([(r + .2, 110), (r + 3, 112), (r + 3, 114.5), (r + 5.4, 117), (r + 5.4, 119.5), (r + 1.5, 121)], n, 'zinc'); M.lathe([(r + 2, 120.6), (r - 3, 126), (r * .55, 131), (3, 134), (1.6, 138), (0, 139)], n, 'zinc')
    names = ('p_film', 'p_curfew', 'p_dance', 'p_match', 'p_coal', 'p_fire', 'p_circus', 'p_choir', 'p_slaughter', 'p_notice', 'p_read', 'p_cat', 'p_hiring', 'p_film', 'p_circus', 'p_dance', 'p_curfew', 'p_coal', 'p_choir', 'p_slaughter'); g = MP.rng(5); k = 0; C = 2 * math.pi * r
    for tier, z in enumerate((13.0, 45.5, 78.0)):
        s = g.uniform(0, 20); s0 = s
        while s < s0 + C - 16 and k < 20:
            w = 23.4 * g.uniform(.86, 1.06); h = w * 32 / 23.3; w = min(w, s0 + C - s - .4); dz = g.uniform(-1.5, 1.8); m = (5, 3, 2)[M.q]; t = np.linspace(s, s + w, m + 1) / r; d = .16 + .05 * (k % 3) + (.35 if M.q == 2 else 0); tl = g.uniform(-.7, .7); rr = r / math.cos(math.pi / max(6, int(n * (1, .6, .4)[M.q]))) + d
            G = np.stack([np.stack([rr * np.cos(t), rr * np.sin(t), np.full(m + 1, z_) + tl * np.linspace(-1, 1, m + 1)], -1) for z_ in (z + dz, z + dz + h)]); U = np.stack([np.stack([np.linspace(.005, .995, m + 1), np.full(m + 1, v)], -1) for v in (.995, .005)]); M.quads(G, U, names[k], 60, flip=True); s += w + g.uniform(-.6, 1.6); k += 1
    M.snow((0, 0, 0), 2 * r + 3, 2 * r + 3, 3.2, hf=lambda x, y: 134.2 - 11.5 * np.clip(np.hypot(x, y) / (r + 2), 0, 1) ** 1.7, pw=2.0) if M.q < 2 else M.lathe([(r + 3, 122), (r * .6, 133), (0, 138)], n, 'snow' if False else 'zinc'); M.skirt(2 * r + 9, 2 * r + 9, 7, 3.4) if M.q < 2 else None
    if M.q == 0: t = np.arange(12) * math.pi / 6; M.hull([(31 * math.cos(a), 31 * math.sin(a), z) for a in t for z in (0, 7)]); M.hull([(27 * math.cos(a), 27 * math.sin(a), z) for a in t for z in (7, 134)])


@model('pump', 'metal')
def _(M):
    """petrol pump of the fifties: faces +x and -x, glass globe, hose on its hook; on its own kerb stone"""
    M.bx(-12, 12, -15, 15, -8, 4, 'concrete', skip='z', bev=.6)
    for g in (1, -1): M.pic('m_pump', -8.6, 8.6, 9, 48.3, g * 7.02, (.01, .01, .99, .99), face=g)
    M.bx(-7, 7, -9, 9, 4, 50, 'steelcream', skip='' if M.q == 2 else 'zZ', long='z'); [M.bx(-7.6, 7.6, -9.6, 9.6, a, b, 'steelred', bev=.5) for a, b in ((4, 9), (48.4, 52))]
    if M.q == 2: M.bx(-5, 5, -6, 6, 52, 62, 'g_white'); return
    M.lat([(3.6, 52), (3.6, 53.4), (6.0, 54.8), (6.6, 58.4), (5.4, 62.4), (3.0, 64.2), (0, 64.6)], 'g_white', 14); M.snow((0, 0, 63.0), 9, 9, 2.4, pw=2.0, over=0); M.snow((0, -7, 51.8), 13, 5, 1.6, over=.1); M.snow((0, 7, 51.8), 13, 5, 1.6, over=.1)
    M.bx(-2, 2, 9.0, 11.4, 30, 38, 'steelgrey', bev=.3); t = np.linspace(0, 1, 11); M.bar([(0, 9 + 5.2 * math.sin(k * math.pi) + 2.2 * k, 44 - 33 * math.sin(k * math.pi * .86) ** 1.0 * 1.0 + k * -2) for k in t], .75, 'g_black', 7); M.bar([(0, 11.4, 31), (0, 12.6, 35), (0, 12.4, 41), (0, 10.6, 43.6)], .85, 'steelgrey', 6); M.skirt(26, 32, 5, 2.4)
    if M.q == 0: M.hbox(-12, 12, -15, 15, -2, 4); M.hbox(-7.5, 7.5, -9.5, 11, 4, 64)


@model('pricemast', 'metal')
def _(M):
    """the prices at the road: board on two pipes, 118 high; faces +x and -x"""
    for y in (-17, 17): M.tube((0, y, -10), (0, y, 118), 1.4, n=8, side='zinc', cap='black')
    M.bx(-1.2, 1.2, -21, 21, 46, 112, 'steelcream', skip='xX' if M.q < 2 else ''); [M.pic('m_price', -20.6, 20.6, 46.3, 111.7, g * 1.3, (.008, .005, .992, .995), face=g) for g in (1, -1)]
    if M.q < 2: [M.bx(-1.9, 1.9, y0, y1, z0, z1, 'steelgrey', long=lg) for y0, y1, z0, z1, lg in ((-21.8, 21.8, 45, 46.4, 'y'), (-21.8, 21.8, 111.6, 113, 'y'), (-22, -20.8, 45, 113, 'z'), (20.8, 22, 45, 113, 'z'))]; M.snow((0, 0, 112.9), 3.8, 43, 2.2, over=.2); [M.skirt(5, 5, 4, 2) for _ in (0,)] if False else None
    if M.q == 0: M.hbox(-1.8, 1.8, -21, 21, 46, 112); M.hbox(-1.4, 1.4, -18.4, -15.6, 0, 46); M.hbox(-1.4, 1.4, 15.6, 18.4, 0, 46)


@model('oilrack', 'metal')
def _(M):
    """tins and cans of oil on an iron stand against the wall of the filling station; 34 wide, origin on the wall"""
    [M.bx(1, 2.2, y - .6, y + .6, 0, 48, 'steelgrey', long='z') for y in (-16, 16)]; [M.bx(12, 13.2, y - .6, y + .6, 0, 34, 'steelgrey', long='z') for y in (-16, 16)]
    for z in (6, 20, 34): M.bx(1, 13, -17, 17, z - .8, z, 'steelgrey')
    if M.q == 2: M.bx(2, 12, -15, 15, 6, 15, 'steelyellow'); M.bx(2, 12, -15, 15, 20, 28, 'steelred'); return
    r = M.r
    for z in (6, 20):
        for k in range(6 if M.q == 0 else 3):
            if r.random() < .9: M.lat([(0, 0), (2.2, 0), (2.2, 8.2), (1.9, 8.6), (.7, 8.8), (.7, 9.6), (0, 9.6)], ('steelyellow', 'steelred', 'steelgrey')[r.integers(3)], 9, at=(7 + r.uniform(-1.4, 1.4), -13 + k * (5.2 if M.q == 0 else 10), z))
    M.bx(3, 11, -14, -3, 34, 43, 'steelyellow', bev=.5); M.bar([(7, -11, 43), (7, -10, 45.4), (7, -7, 45.4), (7, -6, 43)], .4); M.lat([(0, 0), (4.6, 0), (5.0, 9), (4.4, 9), (4.2, 1), (0, 1)], 'zinc', 12, at=(7, 6, 34)); M.snow((7, -8.5, 42.9), 7.4, 10.4, 1.6, over=0)
    if M.q == 0: M.hbox(1, 13, -17, 17, 0, 34); M.hbox(3, 11, -14, 11, 34, 43)


@model('busstop', 'metal')
def _(M):
    """round stop sign on a pole with its timetable; faces +x and -x"""
    M.tube((0, 0, -10), (0, 0, 112), 1.3, n=8, side='zinc', cap='black'); n = (22, 14, 8)[M.q]; t = np.linspace(0, 2 * math.pi, n + 1)
    for g in (1, -1):
        G = np.stack([np.stack([np.full(n + 1, g * 1.7), k * 10.5 * np.cos(t), 101 + k * 10.5 * np.sin(t)], -1) for k in (0, 1)]); M.quads(G, np.stack([np.stack([.5 + .45 * k * np.cos(t), .5 - .45 * k * np.sin(t)], -1) for k in (0, 1)]), 'steelyellow', 40, flip=g < 0)
        [M.bx(*sorted((g * 1.7, g * 2.0)), y0, y1, z0, z1, 'lack_g', long='z', skip='x' if g > 0 else 'X') for y0, y1, z0, z1 in ((-5.2, -2.7, 94.6, 107.4), (2.7, 5.2, 94.6, 107.4), (-2.7, 2.7, 99.8, 102.2))]
        if M.q < 2: M.pic('p_bus', -8, 8, 50, 72, g * 1.9, face=g)
    G = np.stack([np.stack([np.full(n + 1, x), 10.6 * np.cos(t), 101 + 10.6 * np.sin(t)], -1) for x in (-1.75, 1.75)]); M.quads(G, np.stack([np.stack([t / 7, np.full(n + 1, v)], -1) for v in (.1, .2)]), 'iron', 60, flip=True); M.bx(-1.8, 1.8, -8.7, 8.7, 49.3, 72.7, 'steelgrey', skip='xX' if M.q == 2 else '', long='z') if M.q else M.bx(-1.8, 1.8, -8.7, 8.7, 49.3, 72.7, 'steelgrey', long='z')
    if M.q == 0: M.snow((0, 0, 111.2), 2.6, 9, 1.8, over=.1); M.skirt(5, 5, 6, 2.6); M.hbox(-1.4, 1.4, -1.4, 1.4, 0, 112); M.hbox(-1.8, 1.8, -10, 10, 91, 111); M.hbox(-1.8, 1.8, -8.7, 8.7, 49, 73)


# ---- the mason
@model('slabrack', 'stone')
def _(M):
    """sawn slabs leaning on an A of timber, both sides; long along y, 74"""
    for y in (-28, 28): [M.bx(-1.8, 1.8, y - 1.8, y + 1.8, 0, 45, 'beam0', long='z', R=rot3y(g * 11), at=(g * 9.4, 0, 0)) for g in (1, -1)]; M.bx(-20, 20, y - 2, y + 2, 0, 3.4, 'beam1', long='x', bev=.3)
    M.bx(-2, 2, -32, 32, 41.5, 45, 'beam0', bev=.3)
    for g in (1, -1):
        for k, (y, l, h, c) in enumerate((((0, 62, 37, 'g_marble'), (-9, 40, 31, 'g_sandstone'), (12, 34, 27, 'g_granite')) if g > 0 else ((3, 60, 34, 'g_granite'), (-12, 30, 36, 'g_slate'), (8, 38, 26, 'g_marble')))): R = rot3y(g * 11); M.bx(-1.1, 1.1, y - l / 2, y + l / 2, 3.4, 3.4 + h, c, bev=.15, R=R, at=(g * (12.0 + k * 2.6), 0, .5 - k * .4)); top = R @ (0, 0, 3.4 + h) + np.array((g * (12.0 + k * 2.6), 0, .5 - k * .4)); M.snow((top[0], y, top[2] - .2), 2.2, l, 1.5, over=.15) if M.q < 2 else None
    M.snow((0, 0, 44.9), 4, 64, 2.4, over=.3)
    if M.q == 0: M.hull([(x, y, z) for y in (-32, 32) for x, z in ((-20, 0), (20, 0), (7, 44), (-7, 44))])


def rot3y(a): a = math.radians(a); return np.array(((math.cos(a), 0, -math.sin(a)), (0, 1, 0), (math.sin(a), 0, math.cos(a))))


@model('blanks', 'stone')
def _(M):
    """raw blocks on beams and a grave stone half dressed, the mallet left on it; along y"""
    [M.bx(-16, 16, y - 2.4, y + 2.4, 0, 4.4, 'beam2', long='x', bev=.3) for y in (-30, -8, 12, 32)]
    M.bx(-12, 11, -36, -4, 4.4, 22, 'g_sandstone', bev=.8); M.bx(-8, 9, -31, -11, 22, 34, 'g_marble', bev=.7); M.snow((.5, -21, 33.9), 17, 20, 3.2, over=.2); M.snow((-2, -7.4, 21.9), 18, 6, 2.0, over=0) if M.q < 2 else None
    M.bx(-13, 13, 8, 38, 4.4, 10.5, 'g_granite', bev=.5); M.bx(-10, 8, 13, 34, 10.5, 15.0, 'g_marble', bev=.4)
    if M.q == 0: M.lat([(2.0, 0), (2.4, 1), (2.4, 5), (2.0, 6)], 'board2', 9, at=(-4, 20, 17.0), R=np.stack([(0, 0, 1.0), (0, 1.0, 0), (-1.0, 0, 0)], -1)); M.bar([(-7, 20, 17.0), (-7, 28, 16.0)], .6, 'board0', 6); M.bar([(3, 18, 15.4), (5, 26, 15.4)], .45)
    M.snow((-1, 30.5, 14.9), 17, 6, 1.6, over=0) if M.q < 2 else None
    if M.q == 0: M.hbox(-12, 12, -36, -4, 0, 22); M.hbox(-8, 9, -31, -11, 22, 34); M.hbox(-13, 13, 8, 38, 0, 15)


# ---- the brickworks
@model('brickstack', 'brick')
def _(M):
    """hand-stacked bricks on a pallet, 40 x 30 x 34, the top half taken"""
    M.bx(-16, 16, -21, 21, 3.6, 5, 'board1', long='x'); [M.bx(-16, 16, y - 2, y + 2, 0, 3.6, 'beam1', long='x') for y in (-18, 0, 18)]
    def stack(x0, x1, y0, y1, z0, z1): M.bx(x0, x1, y0, y1, z0, z1, 'g_brickends', skip='xXyYz'); [M.pic('g_bricks', y0, y1, z0, z1, x, (0, 0, (y1 - y0) / 42, (z1 - z0) / 28), face=g) for x, g in ((x1, 1), (x0, -1))]; [M.pic('g_brickends', x0, x1, z0, z1, 0, (0, 0, min(1, (x1 - x0) / 28), (z1 - z0) / 28), R=np.array(((0, g, 0), (g, 0, 0), (0, 0, 1.0))) if False else (np.array(((0, -1, 0), (1, 0, 0), (0, 0, 1.0))) if g > 0 else np.array(((0, 1, 0), (-1, 0, 0), (0, 0, 1.0)))), at=(0 if g > 0 else 0, y, 0)) for y, g in ((y1, 1), (y0, -1))]
    stack(-14, 14, -20, 20, 5, 26); stack(-14, 14, -20, 2, 26, 35.4)
    if M.q == 0:
        for k in range(7): x, y = M.r.uniform(-10, 10), M.r.uniform(6, 17); M.bx(-2, 2, -4.2, 4.2, 26 + (k > 4) * 0, 28.6, 'g_clay', R=rot(M.r.uniform(0, 180)), at=(x, y, 0))
    M.snow((0, -9, 35.3), 28, 22, 3.2, over=.1); M.snow((0, 11, 26), 27, 17, 2.6, over=-.4) if M.q < 2 else None
    if M.q == 0: M.hbox(-14, 14, -20, 20, 0, 26); M.hbox(-14, 14, -20, 2, 26, 35)


def pipe(M, c, r, l, ch='g_clay', snow=False):
    """a clay pipe along x with its socket at +x; open ends"""
    R = np.array(((0, 0, 1), (0, 1, 0), (-1, 0, 0.0))); c = np.array(c, float); n = 14; M.lat([(r, -l / 2), (r, l / 2 - 4), (r * 1.26, l / 2 - 3.2), (r * 1.26, l / 2), (r * 1.06, l / 2), (r * 1.06, l / 2 - 3), (r * .84, l / 2 - 3.2), (r * .84, l / 2 - 14)] if M.q < 2 else [(r, -l / 2), (r, l / 2 - 4), (r * 1.26, l / 2)], ch, n, at=c, R=R, ang=35)
    if M.q < 2: M.lat([(r * .84, -l / 2 + 12), (r * .84, -l / 2), (r, -l / 2)], ch, n, at=c, R=R, ang=35); k = max(5, int(n * (1, .6)[M.q])); t = np.linspace(0, 2 * math.pi, k + 1); [M.quads(np.stack([np.stack([np.full(k + 1, x), q * r * .85 * np.cos(t), q * r * .85 * np.sin(t)], -1) for q in (0, 1)]) + c, np.stack([np.stack([.5 + .3 * q * np.cos(t), .5 + .3 * q * np.sin(t)], -1) for q in (0, 1)]), 'black', 40, flip=g < 0) for x, g in ((l / 2 - 13, 1), (-l / 2 + 11, -1))]
    if snow: M.snowbar(c - (l / 2 - .5, 0, 0), c + (l / 2 - 4.5, 0, 0), r, 1.6)


@model('claypipes', 'brick')
def _(M):
    """drain pipes laid up in a heap between stakes: 4, 3 and 1; the pipes along x, 52 long, 60 wide"""
    r = 6.4; w = 2 * r * 1.03
    [M.bx(x - 1.6, x + 1.6, -30, 30, 0, 2.4, 'beam1') for x in (-17, 17)]
    for j, (n, d) in enumerate(((4, 0), (3, 0), (1, -.5))):
        for i in range(n): pipe(M, (M.r.uniform(-1.4, 1.4), (i - (n - 1) / 2 + d) * w * 1.13, 2.6 + r + j * r * 1.86), r, 50, snow=j == 2 or j == 1 and i > 0)
    [M.bx(x - 1.3, x + 1.3, y - 1.3, y + 1.3, -8, 22, 'beam0', long='z') for x in (-15, 15) for y in (-30.6, 30.6)]
    if M.q == 0: M.hull([(x, y, z) for x in (-26, 26) for y, z in ((-31, 0), (31, 0), (31, 15), (-31, 15), (12, 28), (-16, 40), (-3, 40), (-24, 28))])


# ---- crates with goods and a slate stuck in them: 26 along y, 17 across, tipped a little forward
def veg(slate, ch, r, n, sq=(1, 1, .92)):
    def f(M):
        slats(M, 0, 0, 0, 26, 17, 8.5, 'board0', 2); g = MP.rng(len(slate) + int(slate[1]) * 7 + 1); M.bx(-8, 8, -12.4, 12.4, 2, 6.6, ch, skip='z')
        if M.q < 2:
            nx = max(2, int(15.6 / (2 * r) + .35)); ny = max(3, int(24.6 / (2 * r) + .3))
            for lay, z in ((0, 7.4), (1, 7.4 + r * 1.35)):
                for i in range(nx - lay):
                    for j in range(ny - lay):
                        if lay and g.random() < .35 or M.q and lay == 0 and r < 2 and (i + j) % 2: continue
                        M.ball(((i - (nx - 1 - lay) / 2) * 15.0 / nx + g.uniform(-.3, .3), (j - (ny - 1 - lay) / 2) * 24.0 / ny + g.uniform(-.3, .3), z + g.uniform(-.3, .3)), r * g.uniform(.86, 1.08), ch, n, sq, seed=int(g.integers(90)))
        else: M.bx(-7, 7, -11.4, 11.4, 6.6, 7.4 + r * 1.6, ch, skip='z')
        R = rot3y(12); M.pic(slate, -5.6, 5.6, 13.6, 20.4, .3, R=R, at=(-3, 3, 0)); M.bx(-.3, .25, -5.7, 5.7, 13.5, 20.5, 'board1', R=R, at=(-3, 3, 0)) if M.q < 2 else None; M.bar([(-5, 3, 7), (-6, 3, 14)], .3, 'board1', 4) if M.q < 2 else None
        if M.q == 0: M.hbox(-8.8, 8.8, -13.2, 13.2, 0, 11)
    return f
MODELS['veg_cabbage'] = (veg('s0', 'g_cabbage', 3.7, 9), 'wood'); MODELS['veg_potato'] = (veg('s1', 'g_potato', 1.75, 6, (1.25, .95, .85)), 'wood'); MODELS['veg_apple'] = (veg('s2', 'g_apple', 1.8, 7), 'wood'); MODELS['veg_onion'] = (veg('s3', 'g_onion', 1.7, 6), 'wood')


# ---- the smith, the saddler, the goods of the grocer
@model('smithware')
def _(M):
    """wagon wheels leaning on the wall, a bundle of bar iron and two sledge runners; origin on the wall, 84 wide"""
    spoked(M, (9.6, -24, 21.6), 21.5, 2.4, 12, yaw=2, lean=-13); spoked(M, (10.6, 12, 17.8), 17.6, 2.2, 10, yaw=-4, lean=-15)
    for k in range(5 if M.q < 2 else 2): y = 33 + k * 1.7; M.bar([(9.5 + (k % 2) * 1.2, y, 0), (1.0, y - 1.5 + k * .5, 58 + 5 * (k % 3))], .5, 'rust', 5)
    if M.q == 0: M.bar([(12, 34, 6), (12.4, 37, 6), (11, 41, 5.4)], .35, 'rope', 4); M.skirt(18, 80, 3, 2.0); M.hbox(0, 14, -45, -3, 0, 42); M.hbox(0, 14, -5, 29, 0, 35)


@model('collar', 'cloth')
def _(M):
    """a horse collar and a bridle on a peg over the saddler's window; origin on the wall at the peg"""
    n = (22, 13, 8)[M.q]; t = np.linspace(0, 2 * math.pi, n + 1); M.bar([(0, 0, 0), (5.5, 0, 1.4)], .6, 'board1'); G = []; m = (8, 5, 3)[M.q]; a = np.linspace(0, 2 * math.pi, m + 1)
    for k in t: c = np.array((3.4, 6.6 * math.sin(k) * (1 - .22 * math.cos(k)), -11.0 + 11.4 * math.cos(k))); o = MP.unit(np.array((0, math.sin(k), .62 * math.cos(k) + 1e-6))); w = 2.5 - 1.0 * math.cos(k); G.append(c + np.cos(a)[:, None] * o * w * .8 + np.sin(a)[:, None] * np.array((1.0, 0, 0)) * min(w, 2.6))
    G = np.array(G); M.quads(G, np.stack(np.broadcast_arrays(np.linspace(.02, .98, n + 1)[:, None], np.linspace(.02, .98, m + 1)[None]), -1), 'g_leather', 70)
    if M.q < 2: [M.bar([(5.6, g * 5.4, -4), (6.2, g * 7.6, -11), (5.6, g * 5.8, -18)], .55, 'gold', 5) for g in (-1, 1)]; M.bar([(4.6, -1.5, 1), (5.6, -9, -8), (5.0, -10, -20), (4.0, -8, -27), (3.4, -5.5, -21), (3.0, -4, -8), (3.4, -1, .5)], .32, 'g_leather', 5)
    if M.q == 0: M.hbox(0, 6, -9, 9, -26, 2)


@model('trestle')
def _(M):
    """a sloping stand for four crates before the grocer's window; 58 wide, origin on the wall"""
    [M.bx(2, 4.4, y - 1.2, y + 1.2, 0, 27, 'beam1', long='z') for y in (-27, 27)]; [M.bx(25, 27.4, y - 1.2, y + 1.2, 0, 15, 'beam1', long='z') for y in (-27, 27)]; R = rot3y(-22); b = 4 if M.q < 2 else 1
    for k in range(b): M.bx(k * 25.6 / b, (k + 1) * 25.6 / b - .5, -29, 29, 0, 1.2, GREY[k % 4], bev=.15, R=np.array(((math.cos(math.radians(24)), 0, math.sin(math.radians(24))), (0, 1, 0), (-math.sin(math.radians(24)), 0, math.cos(math.radians(24))))), at=(3.4, 0, 26.8))
    M.bx(26.6, 28, -29, 29, 14.6, 19.0, 'board2', bev=.2); [M.bx(4, 26, y - .7, y + .7, 6, 9, 'board0', long='x') for y in (-27, 27)] if M.q < 2 else None
    if M.q == 0: M.hull([(x, y, z) for y in (-29, 29) for x, z in ((2, 0), (28, 0), (28, 17), (2, 28))])


# ---- the shop fronts of the house kit get a name on their blank board and goods in the pane. Origin on the plane it covers, middle, lower edge
def front(name, w, h):
    def f(M):
        n = (3, 2, 1)[M.q]
        for i in range(n): M.pic(name, -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n, 0, h, 0, (i / n, 0, (i + 1) / n, 1))
        if M.q == 0: M.hbox(-.6, .2, -w / 2, w / 2, 0, h)
    return f
for _n, _w, _h in (('grocer', 64, 69), ('hats', 58, 69), ('saddler', 42, 62)): MODELS['win_' + _n] = (front('d_' + _n, _w, _h), 'glass'); MODELS['name_' + _n] = (front('fs_' + _n, _w + 20, 19), 'wood')


# ================================================================ what stands in the windows, modelled and photographed for the sheet
STAGE = {'d_grocer': (64.0, 69.0, 'g_felt1'), 'd_hats': (58.0, 69.0, 'g_felt2'), 'd_saddler': (42.0, 62.0, 'g_felt1')}


def show(name):
    """a stage as large as the pane: the picture of one shop window. x towards the street"""
    Mesh.CH = Mesh.CH or charts(); W, H, wall = STAGE[name]; e = W / 2; M = Mesh(0, 77); r = MP.rng(sum(map(ord, name))); M.bx(-24, 0, -e, e, -1, 0, 'board2'); M.bx(-25, -24, -e, e, 0, H, wall); [M.bx(-24, 0, y, y + 1, 0, H, 'board1') for y in (-e - 1, e)]; M.bx(-24, 0, -e, e, H, H + 1, 'board1')
    def shelf(z, d=9, y0=-e, y1=e): M.bx(-24, -24 + d, y0, y1, z - 1.2, z, 'board0')
    def tin(x, y, z, s=1.0, k=None): k = r.integers(6) if k is None else k; n = 11; t = np.linspace(0, 2 * math.pi, n + 1); R_ = 2.4 * s; h = 6.4 * s; G = np.stack([np.stack([x + R_ * np.cos(t), y + R_ * np.sin(t), np.full(n + 1, z + v)], -1) for v in (0, h)]); M.quads(G, np.stack([np.stack([(k + np.clip(.5 + np.where(t > math.pi, t - 2 * math.pi, t) / 2.6, .01, .99)) / 6, np.full(n + 1, v)], -1) for v in (.75, .25)]), 'g_tins', 60, flip=True); M.lat([(R_, 0), (0, .05)], 'zinc', 11, at=(x, y, z + h))
    def packet(x, y, z, k, w=5.0, h=7.0, a=0.0): u, v = (k % 4) / 4, (k // 4) / 2; M.bx(-1.4, 1.4, -w / 2, w / 2, 0, h, 'g_white', skip='X', R=rot(a), at=(x, y, z)); M.pic('g_boxes', -w / 2, w / 2, 0, h, 1.42, (u + .004, v + .01, u + .246, v + .49), R=rot(a), at=(x, y, z))
    def bottle(x, y, z, ch='g_glassgreen', s=1.0): M.lat([(1.5 * s, 0), (1.5 * s, 6.6 * s), (.6 * s, 9.2 * s), (.55 * s, 11.6 * s), (0, 11.7 * s)], ch, 10, at=(x, y, z)); M.pic('g_boxes', -1.1 * s, 1.1 * s, 2 * s, 5 * s, 1.52 * s, (.504, .51, .746, .99), at=(x, y, z))
    def card(y, z, k, x=-1.5, w=9.0): M.pic('s%d' % k, y - w / 2, y + w / 2, z, z + w * .6, x)
    def hat(x, y, z, ch, s=1.0, tall=6.0, band='g_black', foot=0.0): M.lat([(1.4, 0), (1.0, 1), (.55, 2), (.55, z - foot - 2), (1.6, z - foot - .3), (0, z - foot)], 'board1', 9, at=(x, y, foot)); M.lat([(0, -.1), (6.6 * s, .2), (7.0 * s, .7), (6.6 * s, .9), (4.4 * s, .7), (4.4 * s, 1.0), (4.1 * s, tall * .8 * s), (3.4 * s, tall * s), (1.6, tall * s - .8), (0, tall * s - .9)], ch, 20, at=(x, y, z)); M.lat([(4.5 * s, .8), (4.48 * s, 2.2)], band, 20, at=(x, y, z))
    if name == 'd_grocer':
        shelf(21); shelf(37)
        for y in np.arange(-e + 4, e - 2, 5.4): tin(-19.5, y, 21, .98); tin(-20, y + .3, 37, .92) if abs(y) > 13 else None
        for k, y in enumerate((-9.4, -3.6, 2.2, 8.0)): packet(-20, y, 37, (2, 1, 4, 6)[k])
        for j, n in enumerate((4, 3, 2, 1)): [tin(-9, -18 + (i - (n - 1) / 2) * 5.4, j * 6.6, 1.04, 2) for i in range(n)]
        for j, n in enumerate((4, 3, 2)): [packet(-9, 19 + (i - (n - 1) / 2) * 5.4, j * 7, 1 if j else 3) for i in range(n)]
        for y, ch in ((-4, 'g_glassgreen'), (.4, 'g_glassbrown'), (4.8, 'g_glassgreen')): bottle(-11, y, 0, ch, 1.3)
        for y, ch in ((-3.6, 'g_potato'), (5, 'g_apple')): M.bag((-4.6, y, 0), 8, 6, 4.6, 'bag1', 90); M.ball((-4.6, y, 4.2), 2.5, ch, 9, (1.1, 1, .5), half=True)
        card(-19, .3, 7); card(21, .3, 5)
    if name == 'd_hats':
        shelf(33, 9, -e, e)
        for x, y, z, ch, s, t in ((-9, -22, 13, 'g_felt0', 1, 6), (-14, -11, 22, 'g_felt1', 1, 5.6), (-7, -2, 10, 'g_leather', .95, 5), (-14, 7, 20, 'g_black', .95, 9), (-8, 15, 12.5, 'g_felt1', 1, 6), (-14, 23, 21, 'g_felt0', .95, 5.4)): hat(x, y, z, ch, s, t)
        for y, z, ch, t in ((-21, 36, 'g_felt2', 5.5), (-7, 40, 'g_black', 9), (8, 36, 'g_felt0', 5.5), (22, 39, 'g_leather', 5.4)): hat(-18.5, y, z, ch, .86, t, foot=33)
        for y, ch in ((-13, 'g_leather'), (24, 'g_felt0')): M.lat([(4.6, 0), (5.2, 2), (4.9, 5), (3, 6.6), (0, 7)], ch, 14, at=(-5, y, 0)); M.lat([(5.0, 0), (5.7, 1.2), (5.0, 2.6)], 'g_flourcrust', 14, at=(-5, y, 0))
        card(-23, .2, 4, w=8); card(8, .2, 4, w=8)
    if name == 'd_saddler':
        shelf(27, 8, -e, 1)
        for y in (-17, -8.6): [(M.ball((-16.6, y + g * 1.8, 28.6), 1.7, 'g_leather', 8, (2.4, 1, 1)), M.lat([(1.5, 0), (1.7, 5), (1.5, 6)], 'g_leather', 8, at=(-18.8, y + g * 1.8, 28))) for g in (-1, 1)]
        for y, ch in ((-13, 'g_black'),): [(M.ball((-8, y + g * 2.6, 2.2), 2.4, ch, 9, (2.4, 1, 1)), M.lat([(2.1, 0), (2.4, 9), (2.7, 15), (2.4, 15.2)], ch, 10, at=(-11.6, y + g * 2.6, 2))) for g in (-1, 1)]
        n = 26; t = np.linspace(0, 2 * math.pi, n + 1); a = np.linspace(0, 2 * math.pi, 9); G = [np.array((-14, 10 + 8.0 * math.sin(k) * (1 - .2 * math.cos(k)), 33 + 12.5 * math.cos(k))) + np.cos(a)[:, None] * MP.unit(np.array((0, math.sin(k), .6 * math.cos(k) + 1e-6))) * (2.6 - math.cos(k)) + np.sin(a)[:, None] * np.array((2.6, 0, 0)) for k in t]; M.quads(np.array(G), np.stack(np.broadcast_arrays(np.linspace(.02, .98, n + 1)[:, None], np.linspace(.02, .98, 9)[None]), -1), 'g_leather', 70)
        M.bx(-16, -6, 0, 18, 0, 13, 'g_leather', bev=1.2); M.bx(-15.5, -6.5, -.2, 18.2, 9.0, 10.0, 'g_black'); M.bx(-6, -5.2, 7.6, 10.6, 7.8, 10.8, 'gold'); M.bar([(-11, 5, 13), (-11, 6, 16), (-11, 12, 16), (-11, 13, 13)], .7, 'g_leather'); [M.bar([(-22, y, 47), (-21, y + .8, 38), (-21.5, y + .3, 30)], .45, 'g_leather') for y in (-18, -15.4, -12.8, -10.2, -7.6)]
        card(-13, .2, 6, w=8); M.pic('k1', 0, 14, .4, 4.2, -1.4)
    return M.done()


GOLD = {'d_grocer': 'v_grocer', 'd_hats': 'v_hats', 'd_saddler': 'v_saddler'}


def windows():
    """photographs of the stages, the lettering of the pane over them"""
    ink, mask = (Image.open(ADD + '/' + REL + '/tex/cf_shop_paint_%s.png' % k) for k in ('color', 'mask'))
    for n in WINDOWS:
        W, H_, _ = STAGE[n]; d = 150.0; h = 996; w = int(h * W / H_); im = gl_draw([show(n)], (d, 0, H_ * .60), (0, 0, H_ / 2), 2 * math.degrees(math.atan(H_ / 2 / d)) * .995, (w, h), sun=(.70, -.30, .50), sky=(.52, .50, .47), warm=(1.0, .90, .74), power=1.35, back=(.03, .03, .03))
        a = np.asarray(im, 'f4') / 255; y, x = np.mgrid[:h, :w] / np.array((h, w), 'f4').reshape(2, 1, 1); a = a * (.66 + .46 * np.exp(-((x - .5) ** 2 * 3 + (y - .55) ** 2 * 3)))[..., None]; a = a * .88 + .02
        g = np.clip(1 - np.abs((x + y * .55) % 1.0 - .30) / .10, 0, 1) * .05 + np.clip(1 - np.abs((x + y * .55) % 1.0 - .44) / .03, 0, 1) * .04; a = a + g[..., None] * np.array((.8, .9, 1.0))        # the sky in the glass
        px, py, pw, ph = PAINT[GOLD[n]][:4]; w2 = int(w * .84); h2 = int(w2 * ph / pw); q = np.asarray(ink.crop((px, py, px + pw, py + ph)).resize((w2, h2), Image.LANCZOS), 'f4') / 255; m = np.asarray(mask.crop((px, py, px + pw, py + ph)).resize((w2, h2), Image.LANCZOS), 'f4')[..., None] / 255; x0, y0 = (w - w2) // 2, int(h * .045); a[y0:y0 + h2, x0:x0 + w2] = a[y0:y0 + h2, x0:x0 + w2] * (1 - m) + q * 1.1 * m
        os.makedirs(OUT + '/dev', exist_ok=True); Image.fromarray((np.clip(a, 0, 1) * 255).astype('u1')).save(OUT + '/dev/win_%s.png' % n)
    print('windows', len(WINDOWS), flush=True)


# ================================================================ writing, checking, looking
SLOTS = ('wood', 'soft', 'hard', 'snow', 'sign', 'print')
matname = lambda s: 'cf_shop_%s.vmat' % s if s in ('sign', 'print') else 'cf_out_%s.vmat' % s
matpath = lambda s: '%s/cf_shop_%s.vmat' % (REL, s) if s in ('sign', 'print') else '%s/cf_out_%s.vmat' % (MP.REL, s)


def smd(path, P, NN, U, S):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in SLOTS:
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append(matname(m)[:-5]); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


TALL = ('column', 'pricemast', 'busstop', 'townboard', 'pump', 'slabrack', 'claypipes', 'brickstack', 'blanks', 'breadcart')


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/shops.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used = [], [], set()
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); a = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1); ok = a > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m
            n = 'cf_shop_%s_lod%d' % (m, q); tri.append(len(P)); used |= set(S); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [MP.thin(h) for h in M.hulls]; lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
        hs = []
        for k, h in enumerate(H): n = 'cf_shop_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        t = (0, 40, 100) if m in TALL else (0, 26, 70); open('%s/cf_shop_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_shop_' + m, REL, ms, [(matname(s), matpath(s)) for s in SLOTS if s in used], hs, surface=MODELS[m][1], lod_thresholds=[v / modelio.LOD_SCALE for v in t]))
        J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), hulls=len(H), slots=sorted(used))
    json.dump(J, open(j, 'w'), indent=1); print(len(J), 'models')


def check():
    import re; d = ADD + '/' + REL; J = json.load(open(OUT + '/shops.json')); bad = ['not written: %s' % n for n in MODELS if n not in J] + ['written, not wanted: %s' % n for n in J if n not in MODELS]
    for m, v in J.items():
        a, b, c = v['tris']
        if a >= 5000: bad.append('%s: %d triangles near' % (m, a))
        if c > 600: bad.append('%s: %d triangles far' % (m, c))
        if not a > b > c: bad.append('%s: distance meshes are not lighter: %s' % (m, v['tris']))
        if not v['hulls']: bad.append(m + ': no hull')
    for f in sorted(os.listdir(d)):
        if f.endswith('.vmat'): bad += ['%s: no picture %s' % (f, p) for p in re.findall(r'"(models/[\w/]+\.png)"', open(d + '/' + f, encoding='utf8').read()) if not os.path.exists(ADD + '/' + p)]
        if f.endswith('.vmdl'): bad += ['%s: no file %s' % (f, p) for p in re.findall(r'filename = "(models/[\w/]+\.smd)"', open(d + '/' + f, encoding='utf8').read()) if not os.path.exists(ADD + '/' + p)]
    t = [v['tris'] for v in J.values()]; print('make_shops check: %d models, near %d..%d triangles, far at most %d, 3 materials of our own' % (len(J), min(a[0] for a in t), max(a[0] for a in t), max(a[2] for a in t))); [print(' ', b) for b in bad]; print('ok' if not bad else 'NOT ok (%d)' % len(bad)); return bool(bad)


def draw(names, q=0, cols=6, size=(420, 330)):
    """a sheet of the models, each from in front and a little above"""
    names = list(names or MODELS); T = []
    for n in names:
        P, NN, U, S = mesh(n, q).done(); lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0); c, r = (lo + hi) / 2, np.linalg.norm(hi - lo) / 2; e = MP.unit(np.array((1.0, -.62, .38))); im = gl_draw([(P, NN, U, S)], c + e * r * 2.75, c, 40, size, sun=(.6, -.2, .75)); ImageDraw.Draw(im).text((6, 4), '%s  %d' % (n, len(P)), (255, 255, 255), ImageFont.truetype(FONTS + 'arialbd.ttf', 16)); T.append(im)
    W = Image.new('RGB', (cols * size[0], -(-len(T) // cols) * size[1])); [W.paste(t, (k % cols * size[0], k // cols * size[1])) for k, t in enumerate(T)]; f = OUT + '/dev/pics/models_q%d.jpg' % q; os.makedirs(os.path.dirname(f), exist_ok=True); W.save(f, quality=88); print(f)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]
    if a[0] in ('all', 'sheets'): sheet(SIGN, 'sign'); sheet(PRINT, 'print'); paintsheet(); windows(); sheet(PRINT, 'print')
    if a[0] in ('all', 'sheets', 'models'): materials()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(next((x[2:] for x in a if x.startswith('q=')), 0)))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
