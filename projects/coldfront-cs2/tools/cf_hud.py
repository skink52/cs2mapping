"""mg_coldfront HUD (custom_hud_layout cf_hud .. cf_hud_8): panorama/layout/custom_game/mg_coldfront.xml + styles .css + pictures in
panorama/images/custom_game/cf/, out/hud.json for the script build and the id table in docs/SCRIPT_HUD.md.

usage: cf_hud.py [<addon content out>] [--no-art] [--no-check] [--no-pictures] [--slides N] [--bg DIR]          default out/addon
  --no-art       keep the pictures already there (layout / css work only)
  --no-check     skip the gate (create/hud_check.py over out/hud_states.json at 4:3, 16:9 and 21:9)
  --no-pictures  skip the previews (out/hud/<state>.png and <state>_43.png: the layout with rotations, over grey-box views of the map)
  --slides N     loading slides the css preloads (0 until they exist: a css url without a picture kills the whole layout)

Ids, classes and texts are the table PANELS below: it is written into docs/SCRIPT_HUD.md (HUD-CONTRACT-BEGIN / -END, read by the mock) and
the build fails on a panel or class that the layout and the table do not both have. Static art has no id.
Layout rules: docs/creation/hud.md. Builder and drawing helpers from mg_monsoon's mv_hud.py (commit 639067b9). AI-generated (Claude) for skink52.
"""
import os, re, sys, json, math, glob, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); CREATE = os.path.abspath(os.path.join(ROOT, '..', '..', 'create'))
sys.path.insert(0, CREATE)
import panorama, hud_check
from panorama import P

NAME, PIX = 'mg_coldfront', 'cf'
IMG = 'file://{images}/custom_game/%s/' % PIX
FONT = '"Noto Sans JP", "Noto Sans", Stratum2, Arial'      # CS2 ships Noto; the name still has to be seen in the game once
# the WARFARE brand sheet (private repo): read from there, never copied in here. Without it the pictures use the PC's own fonts
BRAND = os.environ.get('WARFARE_BRAND', 'D:/work/warfare-cloud/design/warfare')
LIVE_TTF = os.path.join(BRAND, 'fonts', 'NotoSansJP-Bold-latin.ttf'); WORD_OTF = os.path.join(BRAND, 'fonts', 'WARFAREDisplay-Regular.otf')
# ---- numbers shared with src/08_cfg_hud.js (checked in cfg_problems)
SIGHT = dict(FOCAL=720, STEP=12, FINE=2, NX=57, NY=31, EDGE_X=672, EDGE_Y=360)
ARC_STEP, TURRET_STEP = 15, 7.5
ARC_N, TUR_N = int(360 / ARC_STEP), int(360 / TURRET_STEP)
# ---- palette: paint, stencil ink, two sides, one alarm colour
INK = (17, 20, 21); PLATE = (20, 24, 25); STEEL = (50, 56, 53); WELL = (17, 20, 20)     # rolled armour, and what is cut into it
BONE = (226, 226, 214); GREY = (150, 156, 154); DIM = (104, 110, 109)
WEST = (126, 164, 192); EAST = (206, 161, 92); WARN = (222, 92, 66); AMBER = (226, 180, 100); GOOD = (160, 206, 138)
SIDE = dict(e=EAST, w=WEST, n=BONE)
# ---- boxes (px at 1080 high). Centre boxes that reach under y 600 are at most 288 wide: on 4:3 CS2's chat takes x 0-576 while someone types
OBJ_W, OBJ_H, OBJ_Y, OBJ_P = 900, 102, 0, 66               # strip: hangs from the top edge over CS2's clock, score and portraits (ours is drawn on top of them); the clock in a tab under it
CELL, CELL0, BADGE = 68, 280, 46; TAB_W, TAB_H = 132, 36; SLAB = 104      # SLAB: the side's name at the outer end
CAP_W, CAP_H, CAP_Y = 256, 46, 108
MSG_W = (220, 300, 420); ANN_H1, ANN_H2, ANN_Y, TOAST_H = 38, 58, 160, 34      # announcements and hints are as wide as their words need (n0 to n2, chosen by 71_hud.js msgSize), one line high when there is one line
TOAST_Y = 224                                              # above y 600: clear of the chat on 4:3, clear of the lock ring
BR_W, BR_H, BR_Y = 772, 204, 312; BR_X = BR_W - 228                 # BR_X: where the deploy half begins
# portraits of the classes: <w|e>_<key>.png, a man of our own soldiers seen in CS2, cut out (tools/class_portraits.py). Private like the soldiers: never in a repo. Without them the map symbols stay
PORTRAITS = os.environ.get('COLDFRONT_PORTRAITS', 'F:/CS2Offload/coldfront_work_20261228/portraits')
WARN_W, WARN_H, WARN_Y = 300, 48, 396
LOW_W = 288
VEH_H, VEH_Y, GUN_H, GUN_Y = 112, 872, 122, 864
END_W, END_H, END_Y = 640, 278, 322                         # under CS2's own ROUND WON (y 190 to 316, seen 28 Dec), over the chat
SB, RING, RET, ARC = 96, 240, 520, 680; FINE = SIGHT['STEP'] // SIGHT['FINE']; RED = (255, 52, 40)
FLAGS = 'abcde'
CLS = [('INFANTRY', 'inf'), ('SNIPER', 'snp'), ('SUPPORT', 'sup'), ('MEDIC', 'med')]


def seq(p, n, first=0): return [p + str(i) for i in range(first, n)]


W20, FL = seq('w', 21), list(FLAGS)
# id, kind (text = Label with the variable t), single classes, swap groups (at most one of a group is on), longest text
PANELS = [
    ('cf_root', 'panel', ['on'], [], None, 'everything (always visible; the class has no style)'),
    ('cf_obj', 'panel', ['show'], [['me_e', 'me_w']], None, 'strip; me = his side'),
    ('cf_flag_*', 'panel', ['contest', 'here'], [['own_e', 'own_w', 'own_n', 'locked'], seq('c', 11), ['by_e', 'by_w']], None, 'flags a to e: owner, capture in tenths, who captures'),
    ('cf_tk_e', 'text', ['bleed'], [], '854', 'tickets'), ('cf_tk_w', 'text', ['bleed'], [], '854', 'tickets'),
    ('cf_tb_e', 'panel', [], [W20], None, 'ticket bar'), ('cf_tb_w', 'panel', [], [W20], None, 'ticket bar'),
    ('cf_clock', 'text', [], [], '30:00', 'time left'),
    ('cf_air', 'panel', ['call'], [['air_e', 'air_w']], None, 'a gunship is up; call = on its way'),
    ('cf_cap', 'panel', ['show', 'contest'], [['l' + f for f in FL], ['own_e', 'own_w', 'own_n', 'locked'], ['by_e', 'by_w']], None, 'the flag he stands at'),
    ('cf_cap_bar', 'panel', [], [W20], None, 'capture'),
    ('cf_tag', 'text', ['on'], [], 'INFANTRY', 'his class'), ('cf_streak', 'text', ['on'], [], '12', 'kills since his last death'),
    ('cf_prompt', 'panel', ['show'], [], None, 'use point'), ('cf_prompt_key', 'text', [], [], 'E', ''), ('cf_prompt_text', 'text', [], [], '(HOLD)  SABOTAGE', ''),
    ('cf_hold', 'panel', ['show'], [], None, 'key held'), ('cf_hold_text', 'text', [], [], 'ROOF GUN', ''), ('cf_hold_bar', 'panel', [], [W20], None, ''),
    ('cf_toast', 'panel', ['show'], [seq('n', 3)], None, 'short message'), ('cf_toast_text', 'text', [], [], 'F  GALIL SNIPER RIFLE', ''),
    ('cf_ann', 'panel', ['show', 'solo'], [['k_round', 'k_good', 'k_bad', 'k_warn'], seq('n', 3)], None, 'announcement; n = width; solo = no second line'),
    ('cf_ann_title', 'text', [], [], 'E TAKEN BY WEST', ''), ('cf_ann_sub', 'text', [], [], 'EAST 12 : 10 WEST', ''),
    ('cf_feed_1', 'text', ['show'], [['t_e', 't_w', 't_n']], 'EAST: 100 TICKETS LEFT', 'event lines'),
    ('cf_feed_2', 'text', ['show'], [['t_e', 't_w', 't_n']], 'EAST: 100 TICKETS LEFT', ''), ('cf_feed_3', 'text', ['show'], [['t_e', 't_w', 't_n']], 'EAST: 100 TICKETS LEFT', ''),
    ('cf_brief', 'panel', ['show'], [seq('k', 4), ['at_base'] + ['at_' + f for f in FL], ['ce', 'cw']], None, 'briefing: class picked, deploy place picked, whose portraits'),
    ('cf_brief_class', 'text', [], [], 'INFANTRY', ''), ('cf_brief_gun', 'text', [], [], 'GALIL AR', ''), ('cf_brief_count', 'text', [], [], '28', 'seconds to deploy'),
    ('cf_brief_n1', 'text', ['full'], [], '32/32', 'men of the class / limit'), ('cf_brief_n2', 'text', ['full'], [], '5/5', ''), ('cf_brief_n3', 'text', ['full'], [], '4/4', ''), ('cf_brief_n4', 'text', ['full'], [], '4/4', ''), ('cf_brief_does', 'text', [], [], 'F  AMMO CRATE', 'the box this class puts down'),
    ('cf_sp_*', 'panel', ['open'], [], None, 'flags a to e as deploy places'),
    ('cf_veh', 'panel', ['show', 'limp', 'low', 'ready', 'bike', 'gun'], [], None, 'tank; bike = a motorbike, gun = he sits behind and shoots'), ('cf_veh_hp', 'panel', [], [W20], None, 'hull'), ('cf_veh_reload', 'panel', [], [W20], None, 'gun, or heat of the roof gun'),
    ('cf_veh_turret', 'panel', [], [seq('r', TUR_N)], None, 'r%d = straight ahead, %g degrees a step clockwise' % (TUR_N // 2, TURRET_STEP)),
    ('cf_veh_seats', 'panel', [], [['s0e', 's0f', 's1e', 's1f']], None, 'my seat (0 driver, 1 roof gun), the other one empty / full'),
    ('cf_veh_ammo', 'text', [], [], '200', ''), ('cf_veh_mate', 'text', [], [], 'Wolfgang1987', 'who sits in the other seat'),
    ('cf_gun', 'panel', ['show', 'warn', 'limit', 'short'], [seq('g', 3), seq('f', 3)], None, 'gunship sight: gun, flares left; warn = missile, limit = out of arc, short = under 10 s'),
    ('cf_gun_left', 'text', [], [], '1:00', 'time on station'), ('cf_gun_hp', 'panel', [], [W20], None, 'aircraft'),
    ('cf_gun_b0', 'panel', [], [W20], None, '25 mm ready'), ('cf_gun_b1', 'panel', [], [W20], None, '40 mm ready'), ('cf_gun_b2', 'panel', [], [W20], None, '105 mm ready'),
    ('cf_xh', 'panel', ['show'], [['x_show', 'x_hot', 'x_limit', 'x_tube', 'x_plain']], None, 'crosshair of a fixed gun, roof gun, launcher; x_plain: the tank\'s driver when his own does not show'), ('cf_xh_heat', 'panel', [], [W20], None, 'heat under it'),
    ('cf_ring', 'panel', ['show'], [['l_off', 'l_seek', 'l_lock'], seq('q', 11)], None, 'launcher lock ring'),
] + sum([[('cf_p_' + k, 'panel', ['show'], [seq('x', 2 * SIGHT['NX'] + 1)], None, note),
          ('cf_p_' + k + '_y', 'panel', [], [seq('y', 2 * SIGHT['NY'] + 1), seq('d', 8)] + ([['l_seek', 'l_lock']] if k == 'lock' else []), None, '')] + ([('cf_p_gun_f', 'panel', [], [seq('f', FINE * FINE), ['load']], None, 'the rest of its place, 2 px steps; load = the gun loads')] if k == 'gun' else [])
         for k, note in (('gun', 'red crosshair: where the round lands'), ('lead', 'mark: aim here'), ('lock', 'mark: the missile\'s target'))], []) + [
    ('cf_arc_%d' % i, 'panel', ['show'], [seq('a', ARC_N), ['a_shell', 'a_tank', 'a_missile']], None, 'threat arc; a%d = ahead, %d degrees a step clockwise' % (ARC_N // 2, ARC_STEP) if i == 1 else '') for i in (1, 2, 3)] + [
    ('cf_end', 'panel', ['show'], [['win_e', 'win_w']], None, 'end of a round'), ('cf_end_title', 'text', [], [], 'EAST WINS', ''), ('cf_end_sub', 'text', [], [], 'EAST 854 : 854 WEST', ''),
    ('cf_end_me', 'text', [], [], 'YOU  38 KILLS  12 FLAGS', '')] + sum([[
        ('cf_end_%d' % i, 'text', [], [['t_e', 't_w']], 'Oberfeldwebel Schmid', 'name, kills, flags' if i == 1 else ''), ('cf_end_k%d' % i, 'text', [], [], '38', ''), ('cf_end_f%d' % i, 'text', [], [], '12', '')] for i in range(1, 6)], [])


def expand():
    out = {}
    for (i, kind, cls, swaps, txt, note) in PANELS:
        for k in ([i[:-1] + f for f in FL] if i.endswith('*') else [i]): out[k] = dict(kind=kind, cls=cls, swaps=swaps, text=txt, note=note)
    return out


# ================================================================ drawing helpers (from mv_hud.py): drawn 3x, saved at 2x
SS = 3
FB = ['C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf']


def HEXC(c): return '#' + ''.join('%02x' % v for v in c)


def font(size, weight='Bold SemiCondensed', first=None):
    for p in ([first] if first else []) + FB:
        if os.path.exists(p):
            f = ImageFont.truetype(p, max(4, int(round(size))))
            try: f.set_variation_by_name(weight)
            except Exception: pass
            return f
    return ImageFont.load_default()


class Art:
    def __init__(self, w, h, k=2):
        self.w, self.h, self.k, self.s = w, h, k, k * SS
        self.im = Image.new('RGBA', (int(w * self.s), int(h * self.s)), (0, 0, 0, 0)); self.d = ImageDraw.Draw(self.im)

    def S(self, *v): return [x * self.s for x in v]

    def _w(self, kw):
        if 'width' in kw: kw['width'] = max(1, int(round(kw['width'] * self.s)))
        return kw

    def rect(self, x0, y0, x1, y1, r=0, **kw):
        kw = self._w(kw); b = self.S(x0, y0, x1, y1); b[2] -= 1; b[3] -= 1; f = kw.get('fill')
        if f and len(f) > 3 and f[3] < 255:                 # PIL replaces the pixels under a see-through fill: lay it over instead
            l = Image.new('RGBA', self.im.size, tuple(f[:3]) + (0,)); ImageDraw.Draw(l).rounded_rectangle(b, r * self.s, fill=f)
            self.im = Image.alpha_composite(self.im, l); self.d = ImageDraw.Draw(self.im); kw.pop('fill')
            if not kw.get('outline'): return
        if r: self.d.rounded_rectangle(b, r * self.s, **kw)
        else: self.d.rectangle(b, **kw)

    def line(self, pts, fill, width=1): self.d.line([(x * self.s, y * self.s) for x, y in pts], fill=fill, width=max(1, int(round(width * self.s))), joint='curve')

    def poly(self, pts, **kw): self.d.polygon([(x * self.s, y * self.s) for x, y in pts], **self._w(kw))

    def circ(self, cx, cy, r, **kw): self.d.ellipse(self.S(cx - r, cy - r, cx + r, cy + r), **self._w(kw))

    def arc(self, cx, cy, r, a0, a1, fill, width):
        """a0, a1 in degrees clockwise from the top; r = the outer edge"""
        self.d.arc(self.S(cx - r, cy - r, cx + r, cy + r), a0 - 90, a1 - 90, fill=fill, width=max(1, int(round(width * self.s))))

    def under(self, blur, alpha, grow=2.4, color=(0, 0, 0)):
        """a dark halo under what is drawn so far: readable over bright sky and pale plaster"""
        al = self.im.getchannel('A').filter(ImageFilter.GaussianBlur(blur * self.s)).point(lambda v: min(255, int(v * grow)) * alpha // 255)
        b = Image.new('RGBA', self.im.size, tuple(color) + (0,)); b.putalpha(al); self.im = Image.alpha_composite(b, self.im); self.d = ImageDraw.Draw(self.im); return self

    def stencil(self, x, y, s, size, fill, track=0.06, anchor='mm', weight='Bold SemiCondensed', gap=0.075):
        """paint-stencil letters: round letters are cut by a bridge through the middle, straight ones keep their shape"""
        big = size >= 19 and os.path.exists(WORD_OTF)       # capitals of 14 px and over: the display face, which needs no bridges
        if big: gap = 0; track *= 0.5
        f = font(size * self.s, weight, WORD_OTF if big else LIVE_TTF); ws = [f.getlength(c) for c in s]; sp = size * self.s * track; W = sum(ws) + sp * (len(s) - 1)
        x0 = x * self.s - (W / 2 if anchor[0] == 'm' else W if anchor[0] == 'r' else 0)
        m = Image.new('L', self.im.size, 0); d = ImageDraw.Draw(m); g = max(1.0, size * self.s * gap)
        for c, w in zip(s, ws):
            d.text((x0, y * self.s), c, font=f, fill=255, anchor='l' + anchor[1])
            if c in 'ABCDEGOPQRSU02345689': cx = x0 + w * {'A': .5, 'D': .5, 'E': .56, 'P': .52, 'R': .5, 'B': .52, '4': .6}.get(c, .5); d.rectangle([cx - g / 2, y * self.s - size * self.s, cx + g / 2, y * self.s + size * self.s], fill=0)
            x0 += w + sp
        c = Image.new('RGBA', self.im.size, tuple(fill[:3]) + (0,)); a = fill[3] if len(fill) > 3 else 255; c.putalpha(m.point(lambda v: v * a // 255))
        self.im = Image.alpha_composite(self.im, c); self.d = ImageDraw.Draw(self.im); return W / self.s

    def hatch(self, x0, y0, x1, y1, step, width, fill):
        l = Image.new('RGBA', self.im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l); s = self.s; H = y1 - y0; x = x0 - H
        while x < x1: d.line([(x * s, y1 * s), ((x + H) * s, y0 * s)], fill=fill, width=int(width * s)); x += step
        m = Image.new('L', self.im.size, 0); ImageDraw.Draw(m).rectangle(self.S(x0, y0, x1, y1), fill=255)
        l.putalpha(ImageChops.multiply(l.getchannel('A'), m)); self.im = Image.alpha_composite(self.im, l); self.d = ImageDraw.Draw(self.im)

    def fade(self, side):
        """alpha runs out to the left ('l'), or to both sides ('b')"""
        x = np.linspace(0, 1, self.im.width); f = np.clip(x / 0.55, 0, 1) ** 1.2 if side == 'l' else (lambda q: q * q * (3 - 2 * q))(np.clip((1 - np.abs(2 * x - 1)) / 0.8, 0, 1))
        a = np.asarray(self.im).copy(); a[..., 3] = (a[..., 3] * f[None, :]).astype(np.uint8); self.im = Image.fromarray(a); self.d = ImageDraw.Draw(self.im); return self

    def save(self, D, name): self.im.resize((int(self.w * self.k), int(self.h * self.k)), Image.LANCZOS).save(os.path.join(D, name + '.png'), optimize=True)


def corners(w, h, cut, which):
    """outline of a plate with some corners cut at 45 degrees, clockwise. which: any of tl tr br bl"""
    c = {k: cut if k in which else 0 for k in ('tl', 'tr', 'br', 'bl')}
    return [p for q in (((0, c['tl']), (c['tl'], 0)), ((w - c['tr'], 0), (w, c['tr'])), ((w, h - c['br']), (w - c['br'], h)), ((c['bl'], h), (0, h - c['bl']))) for p in (q if q[0] != q[1] else q[:1])]


def steel(w, h, cut=10, which=('tl', 'br'), col=STEEL, light=1.0):
    """THE panel: a solid piece of painted armour plate, corners cut like a tank obstacle's, a thin lit edge above. Plain on purpose: no rivets, no wear, no stripes. Everything the HUD shows lies on one"""
    a = Art(w, h); W, H = a.im.size; y = np.linspace(0, 1, H)[:, None]
    v = np.clip(np.array(col)[None, None] * np.broadcast_to(1.0 - .26 * y, (H, W))[..., None] * light, 0, 255); m = Image.new('L', (W, H), 0); pts = [(x * a.s, q * a.s) for x, q in corners(w, h, cut, which)]
    ImageDraw.Draw(m).polygon(pts, fill=255); im = Image.fromarray(v.astype('u1')).convert('RGBA'); im.putalpha(m); d = ImageDraw.Draw(im); d.line(pts + pts[:1], fill=(8, 10, 10, 255), width=int(1.6 * a.s), joint='curve')
    inner = [(x * a.s, q * a.s) for x, q in [(min(max(px, 1.5), w - 1.5), min(max(py, 1.5), h - 1.5)) for px, py in corners(w, h, cut, which)]]; n = len(inner)
    for i in range(n):
        p, q = inner[i], inner[(i + 1) % n]; up = q[0] > p[0] or (q[0] == p[0] and q[1] < p[1]); d.line([p, q], fill=tuple(int(min(255, c * (1.42 if up else .74))) for c in col) + (255,), width=int(1.0 * a.s))
    im.putalpha(m); a.im = im; a.d = ImageDraw.Draw(im); return a


def well(a, x0, y0, x1, y1):
    """a place sunk into the plate: bars and numbers lie in it"""
    a.rect(x0, y0, x1, y1, 0, fill=WELL + (255,)); a.rect(x0, y0, x1, y0 + 1, 0, fill=(6, 8, 8, 255)); a.rect(x0, y1 - 1, x1, y1, 0, fill=tuple(int(c * 1.45) for c in STEEL) + (255,))


def slab(a, pts, c, k=1.0):
    """a field of the side's paint"""
    a.poly(pts, fill=tuple(int(v * k) for v in c) + (255,))


def keycap(a, x, y, w, h, label=None, size=17):
    a.rect(x, y, x + w, y + h, 4, fill=BONE + (240,)); a.rect(x, y + h - 4, x + w, y + h, 3, fill=(168, 166, 156, 255)); a.rect(x, y + h - 6, x + w, y + h - 3, 0, fill=BONE + (240,))
    if label: a.stencil(x + w / 2, y + h / 2 - 1, label, size, INK, gap=0)


# ================================================================ pictures
def art(D):
    # ---------------- strip
    a = steel(OBJ_W, OBJ_P, 18, ('bl', 'br')); W2 = CELL0 - 12; well(a, W2, 4, OBJ_W - W2, 62)
    for x0 in (SLAB + 14, OBJ_W - W2 + 12): well(a, x0, 51, x0 + W2 - SLAB - 26, 58)
    a.save(D, 'strip')
    for s, nm in (('w', 'WEST'), ('e', 'EAST')):           # the name's field: plain steel for the others, painted for his own side
        for mine in (0, 1):
            b = Art(SLAB + 12, OBJ_P); p = [(1.5, 1.5), (SLAB + 11, 1.5), (SLAB - 5, OBJ_P - 1.5), (18.6, OBJ_P - 1.5), (1.5, OBJ_P - 18.6)]; p = p if s == 'w' else [(SLAB + 12 - x, y) for x, y in p]
            slab(b, p, SIDE[s] if mine else STEEL, 1.0 if mine else .72); cx = 50 if s == 'w' else SLAB - 38; b.stencil(cx, 33, nm, 25, INK if mine else SIDE[s], 0.08); b.save(D, 'side_%s%d' % (s, mine))
    steel(TAB_W, TAB_H, 12, ('bl', 'br'), light=.86).save(D, 'tab')
    for nm, c in (('e', EAST), ('w', WEST)):
        b = Art(BADGE, BADGE); b.rect(0, 0, BADGE, BADGE, 2, fill=c + (255,)); b.save(D, 'fb_' + nm)
    b = Art(BADGE, BADGE); b.rect(0, 0, BADGE, BADGE, 2, fill=(38, 43, 42, 255), outline=GREY + (255,), width=1.6); b.save(D, 'fb_n')
    b = Art(BADGE, BADGE); b.rect(0, 0, BADGE, BADGE, 2, fill=(0, 0, 0, 120), outline=DIM + (150,), width=1.2); b.hatch(2, 2, BADGE - 2, BADGE - 2, 8, 1.6, DIM + (120,)); b.save(D, 'fb_x')
    b = Art(BADGE + 8, BADGE + 8); b.rect(0, 0, BADGE + 8, BADGE + 8, 3, outline=WARN + (255,), width=3); b.save(D, 'fb_con')
    b = Art(24, 8); b.poly([(12, 0), (22, 8), (2, 8)], fill=BONE + (255,)); b.under(.8, 200); b.save(D, 'here')
    for l in FLAGS:
        for nm, c in (('i', INK), ('b', BONE)):
            b = Art(BADGE, BADGE); b.stencil(BADGE / 2, BADGE / 2 + 1, l.upper(), 32, c)
            if nm == 'b': b.under(1.2, 210)
            b.save(D, 'l_%s_%s' % (l, nm))
        for nm, c in (('i', INK), ('b', BONE), ('x', DIM)):
            b = Art(30, 30); b.stencil(15, 15.5, l.upper(), 20, c); b.save(D, 'sl_%s_%s' % (l, nm))
    for nm, c in (('e', EAST), ('w', WEST)):               # the aircraft from above: straight wing, four engines
        b = Art(48, 26); s = lambda pts: [(24 + y, 13 + x) for x, y in pts]
        b.poly([(20, 2), (28, 2), (29, 9), (47, 10.5), (47, 14), (29, 15.5), (27.5, 21), (33, 23), (33, 25), (15, 25), (15, 23), (20.5, 21), (19, 15.5), (1, 14), (1, 10.5), (19, 9)], fill=c + (255,))
        for x in (9, 15, 33, 39): b.rect(x - 1.4, 6.5, x + 1.4, 12, 1, fill=c + (255,))
        b.under(1.2, 200); b.save(D, 'air_' + nm)
    b = steel(CAP_W, CAP_H); well(b, 50, 14, 246, 32); b.save(D, 'pl_cap')
    b = Art(190, 14); b.rect(0, 0, 190, 14, fill=WARN + (255,)); b.save(D, 'hatch')
    # ---------------- small panels
    b = Art(26, 22)
    for k in range(2): b.poly([(3, 12 + 7 * k), (10, 5 + 7 * k), (17, 12 + 7 * k), (17, 15.5 + 7 * k), (10, 8.5 + 7 * k), (3, 15.5 + 7 * k)], fill=BONE + (255,))
    m = steel(66, 34, 8); m.im.alpha_composite(b.im, (int(5 * m.s), int(6 * m.s))); m.save(D, 'streak'); steel(156, 34, 8).save(D, 'pl_tag')
    b = steel(LOW_W, 46); b.rect(1.5, 11, 4.5, 44.5, fill=AMBER + (255,)); keycap(b, 14, 6, 34, 34); b.save(D, 'pl_prompt')
    b = steel(LOW_W, 46); well(b, 14, 32, 274, 40); b.save(D, 'pl_hold')
    for i, w in enumerate(MSG_W): steel(w, ANN_H1, 9).save(D, 'ann%d_1' % i); steel(w, ANN_H2, 9).save(D, 'ann%d_2' % i); steel(w, TOAST_H, 8).save(D, 'toast%d' % i)
    for nm, c in (('e', EAST), ('w', WEST), ('n', BONE)):
        b = steel(420, 27, 8, ('bl',)); b.rect(415, 1.5, 418.5, 25.5, fill=c + (255,)); b.save(D, 'feed_' + nm)
    art_brief(D); art_tank(D); art_gunship(D); art_sight(D); art_end(D)


def icon_class(a, x, y, k, c, z=1.0):
    """map symbols of the time, 64 x 44 times z: infantry (crossed belts), marksman (sight), support (box with a wrench), medic (plain cross in the box, never in red)"""
    X = lambda v: x + v * z; Y = lambda v: y + v * z; w = 2.6 * max(z, .6); a.rect(X(0), Y(0), X(64), Y(44), 0, outline=c, width=w)
    if k == 'inf': a.line([(X(1), Y(1)), (X(63), Y(43))], c, w); a.line([(X(63), Y(1)), (X(1), Y(43))], c, w)
    elif k == 'snp':
        a.circ(X(32), Y(22), 12 * z, outline=c, width=w)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): a.line([(X(32 + 5 * dx), Y(22 + 5 * dy)), (X(32 + 17 * dx), Y(22 + 17 * dy))], c, w)
    elif k == 'med': a.line([(X(32), Y(9)), (X(32), Y(35))], c, 6 * z); a.line([(X(19), Y(22)), (X(45), Y(22))], c, 6 * z)
    else:
        a.line([(X(20), Y(22)), (X(44), Y(22))], c, 5 * z)
        for q in (-1, 1): a.arc(X(32 + q * 16), Y(22), 9 * z, 90 * q + 50, 90 * q + 310, c, 4.6 * z)


def art_class(D, nm, k, side, on):
    """one tile, 124 x 128: the man of this class and side in front of a dark ground in his side's colour, symbol in the corner, name on the strip. Not picked: dimmed, almost without colour"""
    t = Art(124, 128); f = '%s/%s_%s.png' % (PORTRAITS, side, k); col = SIDE[side]
    if not os.path.exists(f):
        c = INK if on else GREY; t.rect(0, 0, 124, 128, 2, fill=(BONE + (244,)) if on else (0, 0, 0, 95)); icon_class(t, 30, 18, k, c + (255,)); t.stencil(62, 82, nm, 17, c, 0.1); return t
    W, H = t.im.size; y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(-1, 1, W)[None, :, None]; glow = np.clip(1.15 - np.hypot(x * .9, (y - .42) * 1.7), 0, 1)
    ground = np.array(PLATE) * (.75 - .3 * y) + np.array(col) * (.62 if on else .20) * glow ** 1.4; ground = np.broadcast_to(ground, (H, W, 3)); base = Image.fromarray(np.clip(ground, 0, 255).astype('u1')).convert('RGBA')
    m = Image.open(f).convert('RGBA').resize((W, H), Image.LANCZOS); q = np.asarray(m).astype('f4')
    if not on: g = q[..., :3].mean(2, keepdims=True); q[..., :3] = (q[..., :3] * .35 + g * .65) * .68
    base.alpha_composite(Image.fromarray(np.clip(q, 0, 255).astype('u1'))); a = np.asarray(base).copy(); lo = np.clip((np.linspace(0, 1, H) - .52) / .22, 0, 1)[:, None, None] * (.62 if on else .74); a[..., :3] = (a[..., :3] * (1 - lo)).astype('u1')
    t.im = Image.fromarray(a); t.d = ImageDraw.Draw(t.im); icon_class(t, 6, 6, k, (BONE if on else GREY) + (235,), .36)
    if on: t.rect(0, 80, 124, 103, 0, fill=BONE + (244,)); t.stencil(62, 92, nm, 17, INK, 0.1); t.rect(0, 0, 124, 128, 0, outline=BONE + (255,), width=2.4)
    else: t.stencil(62, 92, nm, 17, GREY, 0.1); t.rect(0, 0, 124, 128, 0, outline=BONE + (40,), width=1)
    return t


def art_brief(D):
    b = steel(BR_W, BR_H, 16); b.rect(BR_X, 12, BR_X + 1.2, BR_H - 12, fill=(12, 14, 14, 255)); b.rect(BR_X + 1.2, 12, BR_X + 2.4, BR_H - 12, fill=(92, 100, 95, 255))
    b.stencil(BR_X + 12, 24, 'DEPLOY', 16, GREY, 0.1, 'lm'); keycap(b, BR_X + 100, 9, 30, 30, 'R', 17)
    # mouse with both buttons: change the class
    m = BR_X - 33; b.rect(m - 13, 150, m + 13, 188, 11, outline=BONE + (255,), width=2); b.line([(m, 151), (m, 166)], BONE + (255,), 2); b.line([(m - 12, 166), (m + 12, 166)], BONE + (255,), 2)
    b.poly([(m - 27, 169), (m - 19, 163), (m - 19, 175)], fill=BONE + (255,)); b.poly([(m + 27, 169), (m + 19, 163), (m + 19, 175)], fill=BONE + (255,))
    b.save(D, 'pl_brief')
    for nm, k in CLS:
        for side in 'we':
            for on in (0, 1): art_class(D, nm, k, side, on).save(D, 'cls_%s_%s%d' % (k, side, on))
    for nm, w in (('b', 62), ('f', 30)):
        for st, f, o in (('x', WELL + (150,), DIM + (170,)), ('o', WELL + (255,), BONE + (230,)), ('s', BONE + (245,), BONE + (255,))):
            if nm + st == 'bx': continue
            b = Art(w, 30); b.rect(0, 0, w, 30, 2, fill=f, outline=o, width=1.3)
            if nm == 'b': b.stencil(w / 2, 15.5, 'BASE', 17, INK if st == 's' else BONE, 0.08)
            b.save(D, 'sp%s_%s' % (nm, st))


def hull(a, cx, cy, k, c, tracks=None):
    """a tank from above without its turret, nose up; k = scale"""
    p = lambda x, y: (cx + x * k, cy + y * k)
    for q in (-1, 1): a.rect(*p(min(q * 17, q * 11), -32), *p(max(q * 17, q * 11), 32), 2 * k, fill=tracks or c)
    a.poly([p(-10, -27), p(-6, -31), p(6, -31), p(10, -27), p(10, 30), p(-10, 30)], fill=c)


def art_tank(D):
    b = steel(LOW_W, VEH_H, 12); well(b, 8, 12, 108, VEH_H - 8)
    hull(b, 56, 56, 1.12, GREY + (255,), DIM + (255,))
    well(b, 146, 14, 278, 28); well(b, 146, 40, 278, 50)
    b.poly([(122, 26), (122, 18), (127, 13), (132, 18), (132, 26)], fill=BONE + (255,)); b.rect(122, 27.5, 132, 30, fill=BONE + (255,))          # shell
    b.poly([(118, 48), (118, 42), (123, 38), (136, 38), (138, 42), (138, 48), (134, 51), (121, 51)], fill=BONE + (255,))                        # hull
    b.save(D, 'pl_veh')
    for nm in ('pl_bike', 'pl_bikeg'):                                             # the motorbike from its side, nose to the right; g: with the row of the passenger's gun
        b = steel(LOW_W, VEH_H, 12); well(b, 8, 12, 108, VEH_H - 8); c = BONE + (255,)
        for x in (26, 86): b.circ(x, 68, 17, outline=c, width=4); b.circ(x, 68, 3, fill=c)
        b.line([(26, 68), (46, 50), (72, 50), (60, 70), (44, 70), (26, 68)], c, 3.4); b.line([(86, 68), (74, 38)], c, 3.6); b.line([(74, 38), (66, 35)], c, 3.4)
        b.poly([(50, 50), (52, 42), (70, 41), (74, 49)], fill=c); b.poly([(20, 44), (24, 40), (49, 43), (49, 49), (30, 49)], fill=c); b.rect(46, 56, 62, 72, 2, fill=c); b.line([(48, 74), (18, 76)], c, 3); b.circ(79, 43, 4, fill=c)
        well(b, 146, 40, 278, 50); b.poly([(118, 48), (118, 42), (123, 38), (136, 38), (138, 42), (138, 48), (134, 51), (121, 51)], fill=c)
        if nm == 'pl_bikeg':
            well(b, 146, 14, 278, 28)
            for x in (120, 126, 132): b.poly([(x, 28), (x, 18), (x + 2, 14), (x + 4, 18), (x + 4, 28)], fill=c)
        b.save(D, nm)
    b = Art(112, VEH_H)
    for q in (-1, 1): x = 56 + q * 15.7; b.rect(x - 4.4, 19, x + 4.4, 93, 2, fill=WARN + (255,))
    b.save(D, 'veh_limp')
    t = Art(112, 112); t.rect(54, 1, 58, 46, fill=BONE + (255,)); t.poly([(47, 45), (65, 45), (70, 52), (69, 66), (63, 72), (49, 72), (43, 66), (42, 52)], fill=BONE + (255,)); t.circ(60, 59, 4, fill=INK + (255,)); t.under(1.0, 230); t.save(D, 'veh_turret')
    for st, c, f in (('e', DIM, None), ('f', GREY, GREY), ('m', INK, BONE)):       # seats: empty, somebody, me
        for nm in ('drv', 'mg'):
            b = Art(30, 26); b.rect(0, 0, 30, 26, 2, fill=BONE + (255,) if st == 'm' else WELL + (255,)); c4 = c + (255,)
            if nm == 'drv':
                b.circ(15, 13, 8, outline=c4, width=2.2); b.circ(15, 13, 2.4, fill=c4)
                for q in (90, 210, 330): b.line([(15, 13), (15 + 7.5 * math.cos(math.radians(q)), 13 + 7.5 * math.sin(math.radians(q)))], c4, 2)
            else: b.line([(4, 9), (26, 9)], c4, 2.4); b.rect(14, 7, 23, 13, fill=c4); b.line([(17, 13), (12, 21)], c4, 2); b.line([(17, 13), (21, 21)], c4, 2)
            b.save(D, 'seat_%s_%s' % (nm, st))


def art_gunship(D):
    b = steel(LOW_W, GUN_H, 12); well(b, 8, 109, 280, 117); b.save(D, 'pl_gun')
    for i, nm in enumerate(('25', '40', '105')):
        for on in (0, 1):
            b = Art(88, 54); b.rect(0, 0, 88, 54, 2, fill=BONE + (255,) if on else WELL + (255,)); b.stencil(44, 24, nm, 31, INK if on else GREY); b.rect(6, 44, 82, 49, fill=(150, 150, 140, 255) if on else (52, 58, 56, 255)); b.save(D, 'gun_%d_%d' % (i, on))
    for on, c in ((0, DIM + (120,)), (1, AMBER + (255,))):
        b = Art(26, 32); b.circ(13, 9, 5, fill=c); b.line([(13, 14), (13, 30)], c, 2.4)
        for q in (-50, -25, 25, 50): b.line([(13 + 8 * math.sin(math.radians(q)), 9 + 8 * math.cos(math.radians(q))), (13 + 15 * math.sin(math.radians(q)), 9 + 15 * math.cos(math.radians(q)))], c, 1.6)
        b.save(D, 'flare_%d' % on)
    c = RET / 2; w = BONE + (235,)
    # 25 mm: fine cross with a small ring. 40 mm: open cross with range ticks. 105 mm: heavy brackets, the blast as a dashed ring
    r = Art(RET, RET)
    r.circ(c, c, 22, outline=w, width=1.8); r.circ(c, c, 1.6, fill=w)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): r.line([(c + 30 * dx, c + 30 * dy), (c + 74 * dx, c + 74 * dy)], w, 1.8)
    r.under(1.6, 150).save(D, 'ret_0')
    r = Art(RET, RET); r.circ(c, c, 1.8, fill=w)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        r.line([(c + 16 * dx, c + 16 * dy), (c + 132 * dx, c + 132 * dy)], w, 2)
        for t in (45, 74, 103, 132): h = 9 if t < 130 else 16; r.line([(c + t * dx - h * dy, c + t * dy - h * dx), (c + t * dx + h * dy, c + t * dy + h * dx)], w, 2)
    r.under(1.6, 150).save(D, 'ret_1')
    r = Art(RET, RET); r.circ(c, c, 2.4, fill=w)
    for q in range(24): r.arc(c, c, 92, q * 15 + 2, q * 15 + 10, w, 2.4)
    for sx in (-1, 1):
        for sy in (-1, 1): r.line([(c + sx * 170, c + sy * 112), (c + sx * 170, c + sy * 150), (c + sx * 122, c + sy * 150)], w, 4)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): r.line([(c + 80 * dx, c + 80 * dy), (c + 124 * dx, c + 124 * dy)], w, 3)
    r.under(1.6, 150).save(D, 'ret_2')
    r = Art(RET, RET); r.circ(c, c, 60, outline=WARN + (255,), width=4); r.line([(c - 42, c + 42), (c + 42, c - 42)], WARN + (255,), 4); r.under(1.6, 150).save(D, 'ret_x')
    f = Art(1000, 640)
    for sx in (0, 1):
        for sy in (0, 1): x, y = 2 + sx * 996, 2 + sy * 636; f.line([(x, y + (1 - 2 * sy) * 46), (x, y), (x + (1 - 2 * sx) * 46, y)], BONE + (170,), 2.4)
    f.under(1.4, 120).save(D, 'gs_frame')
    b = steel(WARN_W, WARN_H, 10, col=WARN); b.stencil(18, 25, 'MISSILE', 30, INK, 0.08, 'lm'); keycap(b, 196, 9, 90, 30, 'SPACE', 17); b.save(D, 'gs_warn')


def art_sight(D):
    c = SB / 2
    for nm, col in (('show', BONE), ('hot', WARN)):
        b = Art(SB, SB); b.circ(c, c, 1.7, fill=col + (255,))
        for dx, dy in ((1, 0), (-1, 0), (0, 1)): b.line([(c + 12 * dx, c + 12 * dy), (c + 28 * dx, c + 28 * dy)], col + (245,), 2.2)
        if nm == 'hot': b.circ(c, c, 36, outline=col + (230,), width=2.2)
        b.under(1.4, 170).save(D, 'x_' + nm)
    b = Art(SB, SB); b.circ(c, c, 22, outline=WARN + (255,), width=3); b.line([(c - 15, c + 15), (c + 15, c - 15)], WARN + (255,), 3); b.under(1.4, 170).save(D, 'x_limit')
    b = Art(SB, SB); b.circ(c, c, 30, outline=BONE + (235,), width=2); b.circ(c, c, 1.8, fill=BONE + (255,))
    for y in (10, 18): b.line([(c - 6 + y / 6, c + y), (c + 6 - y / 6, c + y)], BONE + (235,), 2)
    b.under(1.4, 170).save(D, 'x_tube')
    # the gun's mark: a small red crosshair, 22 px, open in the middle. While the gun loads only the ends of the strokes are left, and those are dim: the shape says it without the colour
    # x_plain: ours in the middle of the screen, for a driver whose own crosshair does not show (CONFIG.TANK.OWN_XHAIR 0)
    for nm, a0, a1, col in (('p_gun', 4, 11, RED + (255,)), ('p_gun_load', 8, 11, RED + (175,)), ('x_plain', 3, 8, BONE + (240,))):
        b = Art(SB, SB)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): b.rect(*[c + v for v in ((min(a0 * dx, a1 * dx) if dx else -1), (min(a0 * dy, a1 * dy) if dy else -1), (max(a0 * dx, a1 * dx) if dx else 1), (max(a0 * dy, a1 * dy) if dy else 1))], fill=col)
        b.under(0.9, 225, 3.2).save(D, nm)
    b = Art(SB, SB); b.poly([(c, c - 19), (c + 19, c), (c, c + 19), (c - 19, c)], outline=AMBER + (255,), width=2.8); b.circ(c, c, 2.4, fill=AMBER + (255,)); b.under(1.4, 190).save(D, 'p_lead')
    for nm, col, L, w in (('seek', AMBER, 10, 2.6), ('lock', WARN, 16, 4)):
        b = Art(SB, SB)
        for sx in (-1, 1):
            for sy in (-1, 1): b.line([(c + sx * 30, c + sy * (30 - L)), (c + sx * 30, c + sy * 30), (c + sx * (30 - L), c + sy * 30)], col + (255,), w)
        b.under(1.4, 190).save(D, 'p_lock_' + nm)
    for nm, col in (('g', RED), ('a', AMBER), ('r', WARN)):
        b = Art(SB, SB); b.poly([(c + 22, c), (c - 6, c - 18), (c + 3, c), (c - 6, c + 18)], fill=col + (255,)); b.under(1.4, 190).save(D, 'edge_' + nm)
    c = RING / 2
    b = Art(RING, RING); b.circ(c, c, 106, outline=GREY + (190,), width=1.6); b.under(1.4, 130).save(D, 'ring_off')
    b = Art(RING, RING); b.circ(c, c, 106, outline=BONE + (235,), width=2.2); b.under(1.4, 150).save(D, 'ring_seek')
    b = Art(RING, RING); b.circ(c, c, 108, outline=WARN + (255,), width=6)
    for q in range(4): b.arc(c, c, 118, q * 90 - 8, q * 90 + 8, WARN + (255,), 14)
    b.under(1.4, 170).save(D, 'ring_lock')
    for n in range(1, 11): b = Art(RING, RING); b.arc(c, c, 109, 0, n * 36, AMBER + (255,), 6.5); b.under(1.2, 140).save(D, 'ring_q%d' % n)
    b = steel(120, 30, 8, col=WARN); b.stencil(60, 15.5, 'LOCKED', 20, INK, 0.1); b.save(D, 'locked')
    c = ARC / 2
    def threat(name, half, col, parts):
        b = Art(ARC, ARC, 1)
        for r, w, al in parts: b.arc(c, c, r, -half, half, col + (al,), w)
        b.poly([(c, 2), (c + 15, 20), (c - 15, 20)], fill=col + (255,)); b.under(2.4, 170)
        b.save(D, name)
    threat('arc_shell', 20, WARN, [(320, 15, 255), (300, 4, 170)]); threat('arc_tank', 15, AMBER, [(320, 8, 235)]); threat('arc_missile', 12, WARN, [(320, 6, 255), (308, 6, 255), (296, 6, 255)])


def art_end(D):
    b = steel(END_W, END_H, 16)
    for i in range(5):
        if i % 2 == 0: b.rect(16, 98 + i * 29, END_W - 16, 127 + i * 29, fill=(24, 28, 27, 255))
    c = GREY + (255,); b.circ(476, 85, 6, outline=c, width=2)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): b.line([(476 + 4 * dx, 85 + 4 * dy), (476 + 10 * dx, 85 + 10 * dy)], c, 2)
    b.line([(567, 75), (567, 95)], c, 2); b.poly([(568, 75), (583, 79.5), (568, 85)], fill=c); b.save(D, 'pl_end')
    for nm, col in (('e', EAST), ('w', WEST), ('n', BONE)):
        b = steel(END_W, 72, 16, ('tl',), col=col, light=1.02); b.save(D, 'end_' + nm)


# ================================================================ layout + css
def build(out, do_art=True, slides=0):
    D = os.path.join(out, 'panorama/images/custom_game', PIX); os.makedirs(D, exist_ok=True)
    if do_art:
        for f in glob.glob(os.path.join(D, '*.png')): os.remove(f)
        art(D)
    h = panorama.Hud(img_url=IMG, img_dir=D, place_prefix='z'); R = h.rule
    url = lambda n: 'url("%s%s.png")' % (IMG, n); cnt = [0]; pics = {}

    def pin(x=None, y=0, w=None, hh=None, right=None, center=False, **more):
        cnt[0] += 1; c = 'z%d' % cnt[0]; p = dict(width='%gpx' % w, height='%gpx' % hh)
        if center: p['horizontal_align'] = 'center'
        elif right is not None: p['horizontal_align'] = 'right'; p['margin_right'] = '%gpx' % right
        else: p['margin_left'] = '%gpx' % (x or 0)
        p['margin_top'] = '%gpx' % y; p.update(more); R('.' + c, **p); return c

    def pic(n):
        if n not in pics: pics[n] = 'i_' + n; R('.i_' + n, background_image=url(n))
        return pics[n]

    def img(n, x, y, w, hh, cls=''): return P(None, ' '.join(c for c in ('Pic', cls, pic(n) if n else '', pin(x, y, w, hh)) if c))

    def lab(id_, x, y, w, hh, size, color=BONE, align='left', cls='', **more):
        up = min(y, int(round(0.23 * size))); y -= up; hh = max(hh + up, int(-(-1.45 * size // 1)))      # Noto Sans JP sits lower in a taller line
        more.setdefault('text_shadow', '0px 1px 2px 2.0 #000000c0')
        return P(id_, (cls + ' ' + pin(x, y, w, hh, font_size='%dpx' % size, color=HEXC(color), text_align=align, **more)).strip(), tag='Label', extra='text="{s:t}"')

    def bar(id_, w, x, y, hh, col, cls='', right=None):
        """a fill of w px in 20 steps: its width is the class w0..w20. Pinned left, or right for one that drains towards the left"""
        k = 'B%d' % w
        if k not in pics:
            pics[k] = 1; R('.' + k, width='0px', transition_property='width', transition_duration='0.12s', transition_timing_function='linear')
            for n in range(21): R('.%s.w%d' % (k, n), width='%gpx' % (w * n / 20.0))
        cnt[0] += 1; c = 'z%d' % cnt[0]; p = dict(height='%gpx' % hh, margin_top='%gpx' % y, background_color=HEXC(col))
        if right is None: p['margin_left'] = '%gpx' % x
        else: p['horizontal_align'] = 'right'; p['margin_right'] = '%gpx' % right
        R('.' + c, **p); return P(id_, (k + ' ' + cls).strip() + ' ' + c)
    BLINK = dict(animation_name='cfblink', animation_iteration_count='infinite')
    R('.HudWrap', width='100%', height='100%'); R('.Root', width='100%', height='100%')      # visible from the start: on a fresh load the client loses the root panel's first class (CS2, 25 Dec 2026); every panel inside is hidden by itself
    R('.Screen', width='100%', height='1080px')
    R('.Screen Label', font_family=FONT, font_weight='bold')      # colour and shadow go on each label: this rule would outweigh them
    R('.Pic', background_size='100% 100%', background_repeat='no-repeat'); R('.Full', overflow='noclip noclip')
    R('.Box', opacity='0', transition_property='opacity', transition_duration='0.15s'); R('.Box.show', opacity='1')
    h.raw("@keyframes 'cfblink' { 0% { opacity: 1; } 50% { opacity: 0.25; } 100% { opacity: 1; } }")
    body = []

    # ---------------------------------------------------------------- sights: under every panel
    S = SIGHT
    R('.SLayer', width='100%', height='1080px'); R('.SCol', width='%dpx' % SB, height='1080px', horizontal_align='center', opacity='0', overflow='noclip noclip', transition_property='transform', transition_duration='0.06s', transition_timing_function='linear')
    R('.SCol.show', opacity='1')
    R('.SRow', width='%dpx' % SB, height='%dpx' % SB, margin_top='%dpx' % (540 - SB // 2), overflow='noclip noclip', transition_property='transform', transition_duration='0.06s', transition_timing_function='linear')
    for k in range(2 * S['NX'] + 1): R('.SCol.x%d' % k, transform='translatex(%dpx)' % ((k - S['NX']) * S['STEP']))
    for k in range(2 * S['NY'] + 1): R('.SRow.y%d' % k, transform='translatey(%dpx)' % ((k - S['NY']) * S['STEP']))
    R('.SArt', width='%dpx' % SB, height='%dpx' % SB, background_size='100% 100%', background_repeat='no-repeat')
    for k in ('gun', 'lead'): R('.SArt.S_' + k, background_image=url('p_' + k))
    R('.SFine', width='%dpx' % SB, height='%dpx' % SB, overflow='noclip noclip', transition_property='transform', transition_duration='0.06s', transition_timing_function='linear'); R('.SFine.load .SArt.S_gun', background_image=url('p_gun_load'))
    for k in range(FINE * FINE): R('.SFine.f%d' % k, transform='translate3d(%dpx, %dpx, 0px)' % ((k % FINE - FINE // 2) * S['FINE'], (k // FINE - FINE // 2) * S['FINE']))
    for k in ('seek', 'lock'): R('.SRow.l_%s .S_lock' % k, background_image=url('p_lock_' + k))
    for k in range(8):
        R('.SRow.d%d .SArt' % k, transform='rotateZ(%ddeg)' % (k * 45))
        for m, e in (('gun', 'g'), ('lead', 'a'), ('lock', 'r')): R('.SRow.d%d .SArt.S_%s' % (k, m), background_image=url('edge_' + e))
    sight = [P('cf_p_' + k, 'SCol', [P('cf_p_' + k + '_y', 'SRow', [P('cf_p_gun_f', 'SFine', [P(None, 'Full SArt S_gun')]) if k == 'gun' else P(None, 'Full SArt S_' + k)])]) for k in ('gun', 'lead', 'lock')]
    for k in ('show', 'hot', 'limit', 'tube', 'plain'): R('.Xh.x_' + k + ' .XhP', background_image=url('x_' + k))
    sight.append(P('cf_xh', 'Box Xh ' + pin(None, 540 - 48, 96, 112, center=True), [img('', 0, 0, 96, 96, 'XhP'), bar('cf_xh_heat', 64, 16, 100, 5, AMBER)]))
    R('.Ring.l_off .RingP', background_image=url('ring_off')); R('.Ring.l_seek .RingP', background_image=url('ring_seek')); R('.Ring.l_lock .RingP', background_image=url('ring_lock'))
    R('.Ring.q0 .RingQ', opacity='0')
    for n in range(1, 11): R('.Ring.q%d .RingQ' % n, background_image=url('ring_q%d' % n))
    R('.RingW', opacity='0'); R('.Ring.l_lock .RingW', opacity='1')
    sight.append(P('cf_ring', 'Box Ring ' + pin(None, 540 - RING // 2, RING, RING + 38, center=True), [img('', 0, 0, RING, RING, 'RingP'), img('', 0, 0, RING, RING, 'RingQ'), img('locked', (RING - 120) // 2, RING + 6, 120, 30, 'RingW')]))
    for t in ('shell', 'tank', 'missile'): R('.Arc.a_' + t, background_image=url('arc_' + t))
    for n in range(ARC_N): R('.Arc.a%d' % n, transform='rotateZ(%ddeg)' % ((n - ARC_N // 2) * ARC_STEP))
    for i in (1, 2, 3): sight.append(P('cf_arc_%d' % i, 'Box Pic Full Arc ' + pin(None, 540 - ARC // 2, ARC, ARC, center=True)))
    body.append(P(None, 'SLayer', sight))

    # ---------------------------------------------------------------- gunship: frame, reticle, warning, the box at the bottom
    for i in range(3): R('.Gs.g%d .GsRet' % i, background_image=url('ret_%d' % i)); R('.Gs.g%d .GsG%d' % (i, i), background_image=url('gun_%d_1' % i))
    R('.Gs.limit .GsRet', background_image=url('ret_x')); R('.GsWarn', opacity='0'); R('.Gs.warn .GsWarn', opacity='1', animation_duration='0.5s', **BLINK)
    R('.Gs.short .GsLeft', color=HEXC(WARN)); R('.GsFl', background_image=url('flare_0')); R('.Gs.f0 .GsFl', background_image=url('flare_0')); R('.Gs.f1 .GsF1', background_image=url('flare_1')); R('.Gs.f2 .GsFl', background_image=url('flare_1'))
    for i in range(3): R('.Gs.g%d .GsB%d' % (i, i), background_color=HEXC(INK))
    box = [img('pl_gun', 0, 0, LOW_W, GUN_H), lab('cf_gun_left', 12, 2, 130, 42, 34, BONE, 'left', 'GsLeft'), img('', 220, 7, 26, 32, 'GsFl GsF1'), img('', 250, 7, 26, 32, 'GsFl')]
    for i in range(3): box += [img('gun_%d_0' % i, 8 + i * 92, 48, 88, 54, 'GsG%d' % i), bar('cf_gun_b%d' % i, 76, 14 + i * 92, 92, 5, AMBER, 'GsB%d' % i)]
    box.append(bar('cf_gun_hp', 272, 8, 110, 6, BONE))
    body.append(P('cf_gun', 'Box Gs ' + pin(None, 0, 1000, 1080, center=True), [img('gs_frame', 0, 220, 1000, 640, 'Full'), img('', (1000 - RET) // 2, 540 - RET // 2, RET, RET, 'Full GsRet'),
                img('gs_warn', (1000 - WARN_W) // 2, WARN_Y, WARN_W, WARN_H, 'GsWarn'), P(None, pin((1000 - LOW_W) // 2, GUN_Y, LOW_W, GUN_H), box)]))

    # ---------------------------------------------------------------- strip
    BW = CELL0 - 12 - SLAB - 26; TW = SLAB + 14; TX = OBJ_W - TW - BW
    kids = [img('tab', (OBJ_W - TAB_W) // 2, OBJ_P - 2, TAB_W, TAB_H), img('strip', 0, 0, OBJ_W, OBJ_P), img('side_w0', 0, 0, SLAB + 12, OBJ_P, 'SdW'), img('side_e0', OBJ_W - SLAB - 12, 0, SLAB + 12, OBJ_P, 'SdE'),
            lab('cf_tk_w', TW, 3, BW, 46, 38, WEST, 'center', 'Tk'), lab('cf_tk_e', TX, 3, BW, 46, 38, EAST, 'center', 'Tk'),
            bar('cf_tb_w', BW, TW, 52, 5, WEST), bar('cf_tb_e', BW, None, 52, 5, EAST, right=TW),
            lab('cf_clock', OBJ_W // 2 - 60, OBJ_P + 1, 120, 32, 25, BONE, 'center'), P('cf_air', 'Pic Air ' + pin((OBJ_W + TAB_W) // 2 + 8, OBJ_P + 5, 48, 26))]
    R('.Tk.bleed', color=HEXC(WARN), animation_duration='1.0s', **BLINK); R('.Obj.me_w .SdW', background_image=url('side_w1')); R('.Obj.me_e .SdE', background_image=url('side_e1'))
    R('.Air', opacity='0')
    for s in 'ew': R('.Air.air_' + s, opacity='1', background_image=url('air_' + s))
    R('.Air.call', animation_duration='0.7s', **BLINK)
    R('.FlB', background_image=url('fb_n')); R('.own_n .FlB', background_image=url('fb_n')); R('.own_e .FlB', background_image=url('fb_e')); R('.own_w .FlB', background_image=url('fb_w')); R('.locked .FlB', background_image=url('fb_x'))
    for l in FLAGS:
        R('.FlL_' + l, background_image=url('l_%s_b' % l))
        for s in 'ew': R('.own_%s .FlL_%s' % (s, l), background_image=url('l_%s_i' % l))
    R('.locked .FlL', opacity='0.35'); R('.FlP', width='0px', height='%dpx' % BADGE, transition_property='width', transition_duration='0.2s')
    for n in range(11): R('.Fl.c%d .FlP' % n, width='%gpx' % (BADGE * n / 10.0))
    for s in 'ew': R('.by_%s .FlP' % s, background_color=HEXC(SIDE[s])); R('.by_%s .CapF' % s, background_color=HEXC(SIDE[s]))
    R('.FlC', opacity='0'); R('.contest .FlC', opacity='1', animation_duration='0.6s', **BLINK); R('.FlH', opacity='0'); R('.here .FlH', opacity='1')
    o = (CELL - BADGE) // 2
    for i, l in enumerate(FLAGS):
        kids.append(P('cf_flag_' + l, 'Fl ' + pin(CELL0 + i * CELL, 0, CELL, OBJ_P + 8), [img('', o, 7, BADGE, BADGE, 'FlB'), P(None, 'FlP ' + pin2(R, cnt, o, 7)), img('', o, 7, BADGE, BADGE, 'FlL FlL_' + l),
                                                                                      img('fb_con', o - 4, 3, BADGE + 8, BADGE + 8, 'FlC'), img('here', CELL // 2 - 12, 55, 24, 8, 'FlH')]))
    body.append(P('cf_obj', 'Box Obj ' + pin(None, OBJ_Y, OBJ_W, OBJ_H, center=True), kids))
    R('.CapF', background_color=HEXC(BONE))
    for l in FLAGS:
        R('.Cap.l%s .CapL' % l, background_image=url('l_%s_b' % l))
        for s in 'ew': R('.Cap.own_%s.l%s .CapL' % (s, l), background_image=url('l_%s_i' % l))
    body.append(P('cf_cap', 'Box Cap ' + pin(None, CAP_Y, CAP_W, CAP_H, center=True), [img('pl_cap', 0, 0, CAP_W, CAP_H), img('', 9, 5, 36, 36, 'FlB'), img('', 9, 5, 36, 36, 'CapL'),
                bar('cf_cap_bar', 190, 53, 16, 14, BONE, 'CapF'), img('hatch', 53, 16, 190, 14, 'FlC')]))

    # ---------------------------------------------------------------- announcement, toast, prompt, hold, feed, class tag
    for k, c in (('round', BONE), ('good', GOOD), ('bad', WARN), ('warn', WARN)):          # the news' colour: the words and a thin line at both ends
        R('.Ann.k_%s .AnnL' % k, background_color=HEXC(c)); R('.Ann.k_%s .AnnT' % k, color=HEXC(c))
    top = MSG_W[-1]
    for i, w in enumerate(MSG_W):
        R('.Ann.n%d .AnnP' % i, background_image=url('ann%d_2' % i), width='%dpx' % w); R('.Ann.solo.n%d .AnnP' % i, background_image=url('ann%d_1' % i), width='%dpx' % w, height='%dpx' % ANN_H1)
        R('.Ann.n%d .AnnW' % i, width='%dpx' % w); R('.Toast.n%d .ToaP' % i, background_image=url('toast%d' % i), width='%dpx' % w)
    R('.AnnL', width='3px', height='%dpx' % (ANN_H2 - 24), margin_top='12px'); R('.Ann.solo .AnnL', height='%dpx' % (ANN_H1 - 20), margin_top='10px'); R('.AnnR', horizontal_align='right', margin_right='11px'); R('.AnnQ', margin_left='11px')
    R('.AnnW', horizontal_align='center', width='%dpx' % MSG_W[0], height='%dpx' % ANN_H2)
    body.append(P('cf_ann', 'Box Ann ' + pin(None, ANN_Y, top, ANN_H2, center=True), [P(None, 'Pic AnnP ' + pin(None, 0, top, ANN_H2, center=True)), P(None, 'AnnW', [P(None, 'AnnL AnnQ'), P(None, 'AnnL AnnR')]),
        lab('cf_ann_title', 0, 4, top, 30, 23, BONE, 'center', 'AnnT', letter_spacing='2px'), lab('cf_ann_sub', 0, 33, top, 20, 15, BONE, 'center', letter_spacing='1px')]))
    body.append(P('cf_toast', 'Box Toast ' + pin(None, TOAST_Y, top, TOAST_H, center=True), [P(None, 'Pic ToaP ' + pin(None, 0, top, TOAST_H, center=True)), lab('cf_toast_text', 0, 4, top, 27, 19, BONE, 'center', letter_spacing='1px')]))
    body.append(P('cf_prompt', 'Box ' + pin(None, 612, LOW_W, 46, center=True), [img('pl_prompt', 0, 0, LOW_W, 46), lab('cf_prompt_key', 14, 8, 34, 28, 22, INK, 'center', text_shadow='0px 0px 0px 0.0 #00000000'),
                                                                               lab('cf_prompt_text', 60, 9, 216, 30, 20, BONE, 'left', letter_spacing='1px')]))
    body.append(P('cf_hold', 'Box ' + pin(None, 560, LOW_W, 46, center=True), [img('pl_hold', 0, 0, LOW_W, 46), lab('cf_hold_text', 14, 4, 260, 26, 19, BONE, 'center', letter_spacing='2px'), bar('cf_hold_bar', 260, 14, 33, 6, AMBER)]))
    for t in 'ewn': R('.Feed.t_' + t, background_image=url('feed_' + t))
    R('.Feed', background_size='100% 100%', padding='1px 16px 0px 0px')
    for i in (1, 2, 3): body.append(lab('cf_feed_%d' % i, None, 198 + (i - 1) * 30, 420, 27, 19, BONE, 'right', 'Box Feed', horizontal_align='right', margin_right='24px'))
    for q, w in (('Tag', 156), ('Streak', 66)): R('.' + q, opacity='0', background_size='%dpx 34px' % w, background_repeat='no-repeat', padding='4px 12px 0px 12px'); R('.%s.on' % q, opacity='1')
    R('.Tag', background_image=url('pl_tag')); R('.Streak', background_image=url('streak'))
    body.append(P('cf_tag', 'Tag ' + pin(26, 332, 156, 34, font_size='19px', color=HEXC(BONE), text_align='left', letter_spacing='1px', text_shadow='0px 1px 2px 2.0 #000000c0'), tag='Label', extra='text="{s:t}"'))
    body.append(P('cf_streak', 'Streak ' + pin(188, 332, 66, 34, font_size='19px', color=HEXC(BONE), text_align='right', text_shadow='0px 1px 2px 2.0 #000000c0'), tag='Label', extra='text="{s:t}"'))

    # ---------------------------------------------------------------- briefing
    kids = [img('pl_brief', 0, 0, BR_W, BR_H), P(None, 'BrA ' + pin(18, 1, BR_W - 19, 3))]
    for q in 'we': R('.Br.c%s .BrA' % q, background_color=HEXC(SIDE[q]))
    for i, (nm, k) in enumerate(CLS):
        for q in 'we': R('.Br.c%s .BrT%d' % (q, i), background_image=url('cls_%s_%s0' % (k, q))); R('.Br.c%s.k%d .BrT%d' % (q, i, i), background_image=url('cls_%s_%s1' % (k, q)))
        kids += [img('cls_%s_w0' % k, 10 + i * 132, 10, 124, 128, 'BrT%d' % i), lab('cf_brief_n%d' % (i + 1), 10 + i * 132, 111, 124, 24, 17, BONE, 'center', 'BrN')]
    R('.BrN.full', color=HEXC(WARN))
    kids += [lab('cf_brief_does', 172, 171, 250, 24, 18, AMBER, 'left', letter_spacing='1px'), lab('cf_brief_class', 14, 142, 330, 32, 26, BONE, 'left', letter_spacing='2px'), lab('cf_brief_gun', 14, 171, 230, 24, 18, GREY, 'left', letter_spacing='1px'),
             lab('cf_brief_count', BR_X + 140, 2, 76, 58, 48, BONE, 'right')]
    R('.SpB', background_image=url('spb_o')); R('.Br.at_base .SpB', background_image=url('spb_s')); kids.append(img('', BR_X + 16, 72, 62, 30, 'SpB'))
    R('.SpF', background_image=url('spf_x')); R('.open .SpF', background_image=url('spf_o'))
    for i, l in enumerate(FLAGS):
        R('.SpL_' + l, background_image=url('sl_%s_x' % l)); R('.open .SpL_' + l, background_image=url('sl_%s_b' % l))
        R('.Br.at_%s .SpF_%s' % (l, l), background_image=url('spf_s')); R('.Br.at_%s .SpL_%s' % (l, l), background_image=url('sl_%s_i' % l))
        kids.append(P('cf_sp_' + l, pin(BR_X + 16 + i * 40, 112, 30, 30), [img('', 0, 0, 30, 30, 'SpF SpF_' + l), img('', 0, 0, 30, 30, 'SpL_' + l)]))
    body.append(P('cf_brief', 'Box Br ' + pin(None, BR_Y, BR_W, BR_H, center=True), kids))

    # ---------------------------------------------------------------- tank
    for q in ('VhB', 'VhG', 'Vh.bike .VhT', 'Vh.bike.gun .VhB'): R('.' + q, opacity='0')
    R('.Vh.bike .VhB', opacity='1'); R('.Vh.bike.gun .VhG', opacity='1'); R('.Vh.bike.gun .VhB', opacity='0')
    R('.VhL', opacity='0'); R('.Vh.limp .VhL', opacity='1', animation_duration='0.7s', **BLINK); R('.Vh.low .VhHp', background_color=HEXC(WARN)); R('.Vh.ready .VhRe', background_color=HEXC(BONE))
    for n in range(TUR_N): R('.Tur.r%d' % n, transform='rotateZ(%gdeg)' % ((n - TUR_N // 2) * TURRET_STEP))
    R('.Tur', transition_property='transform', transition_duration='0.12s', transition_timing_function='linear')
    for s, drv, mg in (('s0e', 'm', 'e'), ('s0f', 'm', 'f'), ('s1e', 'e', 'm'), ('s1f', 'f', 'm')): R('.%s .StD' % s, background_image=url('seat_drv_' + drv)); R('.%s .StM' % s, background_image=url('seat_mg_' + mg))
    body.append(P('cf_veh', 'Box Vh ' + pin(None, VEH_Y, LOW_W, VEH_H, center=True), [
        img('pl_veh', 0, 0, LOW_W, VEH_H, 'VhT'), img('pl_bike', 0, 0, LOW_W, VEH_H, 'VhB'), img('pl_bikeg', 0, 0, LOW_W, VEH_H, 'VhG'), img('veh_limp', 0, 0, 112, VEH_H, 'VhL'), P('cf_veh_turret', 'Pic Tur VhT ' + pic('veh_turret') + ' ' + pin(0, 0, 112, 112)),
        bar('cf_veh_reload', 132, 146, 15, 12, AMBER, 'VhRe'), bar('cf_veh_hp', 132, 146, 41, 8, BONE, 'VhHp'),
        P('cf_veh_seats', pin(120, 58, 66, 26), [img('', 0, 0, 30, 26, 'StD'), img('', 34, 0, 30, 26, 'StM')]), lab('cf_veh_ammo', 196, 56, 82, 32, 25, BONE, 'right'), lab('cf_veh_mate', 120, 87, 158, 22, 16, GREY, 'left')]))

    # ---------------------------------------------------------------- end of the round
    R('.EndH', background_image=url('end_n'))
    for s in 'ew': R('.End.win_%s .EndH' % s, background_image=url('end_' + s)); R('.EndN.t_' + s, color=HEXC(SIDE[s]))
    flat = dict(text_shadow='0px 0px 0px 0.0 #00000000')
    kids = [img('pl_end', 0, 0, END_W, END_H), img('', 0, 0, END_W, 72, 'EndH'), lab('cf_end_title', 20, 3, END_W - 40, 44, 36, INK, 'center', letter_spacing='6px', **flat), lab('cf_end_sub', 20, 44, END_W - 40, 24, 18, INK, 'center', letter_spacing='1px', **flat)]
    for i in range(1, 6): y = 99 + (i - 1) * 29; kids += [lab('cf_end_%d' % i, 30, y, 390, 28, 21, BONE, 'left', 'EndN'), lab('cf_end_k%d' % i, 436, y, 80, 28, 21, BONE, 'center'), lab('cf_end_f%d' % i, 532, y, 80, 28, 21, BONE, 'center')]
    kids.append(lab('cf_end_me', 20, 246, END_W - 40, 28, 20, BONE, 'center', letter_spacing='1px'))
    body.append(P('cf_end', 'Box End ' + pin(None, END_Y, END_W, END_H, center=True), kids))
    if slides: body.append(h.preload(NAME, slides=slides, radar=False, icon=True, prefix='CfPre'))
    # CS2's scoreboard and team menu are drawn UNDER a custom HUD: ours goes while they are up
    for anc in ('HUD_SCOREBOARD_VISIBLE', 'HUD_ENDOFMATCH_VISIBLE', 'HUD_TEAMMENU_VISIBLE'): R('.%s .Screen' % anc, visibility='collapse')
    dyn = '^(' + '|'.join(sorted({re.escape(c) for e in expand().values() for c in e['cls'] + sum(e['swaps'], [])})) + ')$'
    xp, cp = h.write(out, NAME, P('cf_root', 'Root', [P(None, 'Screen', body)]), dynamic=dyn)
    return xp, cp, D


def pin2(R, cnt, x, y):                                    # a place without a size: the fill of a badge gets its width from a class
    cnt[0] += 1; R('.z%d' % cnt[0], margin_left='%dpx' % x, margin_top='%dpx' % y); return 'z%d' % cnt[0]


# ================================================================ checks
def problems(xp, cp, D, out):
    con = expand(); xml = open(xp, encoding='utf-8').read(); css = open(cp, encoding='utf-8').read(); bad = []
    tags = {i: (t, c) for t, i, c in re.findall(r'<(\w+) id="([^"]+)" class="([^"]*)"', xml)}
    bad += ['in the table, not in the layout: ' + i for i in con if i not in tags] + ['in the layout, not in the table: ' + i for i in tags if i not in con]
    names = set(re.findall(r'\.([A-Za-z_][\w-]*)', css))
    for i, e in con.items():
        if i in tags and (tags[i][0] == 'Label') != (e['kind'] == 'text'): bad.append(i + ' is a ' + tags[i][0])
        for c in e['cls'] + sum(e['swaps'], []):
            if c not in names: bad.append('%s: class %s has no css rule' % (i, c))
    for u in sorted(set(re.findall(r'custom_game/%s/([\w.]+)' % PIX, css))):
        if not os.path.exists(os.path.join(D, u)): bad.append('css names a missing picture: ' + u)
    used = set(re.findall(r'custom_game/%s/([\w.]+)' % PIX, css)); bad += ['picture without a use: ' + f for f in os.listdir(D) if f not in used]
    for u in sorted(set(re.findall(r'\{images\}/(map_icons/[^"]+)', css))):
        if not os.path.exists(os.path.join(out, 'panorama/images', u)): bad.append('preload names a missing file: ' + u)
    cls = {c for e in con.values() for c in e['cls'] + sum(e['swaps'], [])}
    if len(tags) > 300 or len(cls) > 500: bad.append('%d ids, %d switched classes' % (len(tags), len(cls)))
    js = open(os.path.join(ROOT, 'src', '08_cfg_hud.js'), encoding='utf-8').read()
    m = re.search(r'SIGHT:\s*\{([^}]*)\}', js); vals = [('SIGHT.' + k, v, re.search(r'\b%s:\s*([\d.]+)' % k, m.group(1)) if m else None) for k, v in SIGHT.items()]
    vals += [('ARC.STEP', ARC_STEP, re.search(r'ARC:\s*\{[^}]*\bSTEP:\s*([\d.]+)', js)), ('TURRET', TURRET_STEP, re.search(r'\bTURRET:\s*([\d.]+)', js))]
    bad += ['08_cfg_hud.js %s is %s, the layout is built for %s' % (k, q.group(1) if q else 'missing', v) for k, v, q in vals if not q or float(q.group(1)) != float(v)]
    return bad, len(tags), len(cls)


def short(l):
    m = [re.match(r'^([a-z_]*?)(\d+)$', c) for c in l]
    return '`%s`-`%s`' % (l[0], l[-1]) if len(l) > 4 and all(m) and len({q.group(1) for q in m}) == 1 else ' '.join('`%s`' % c for c in l)


def write_docs(n_ids, n_cls):
    con = expand(); os.makedirs(os.path.join(ROOT, 'out'), exist_ok=True)
    json.dump(dict(layout=NAME, ids=sorted(con), texts={i: e['text'] for i, e in con.items() if e['text']}, classes={i: dict(one=e['cls'], swap=e['swaps']) for i, e in con.items()}), open(os.path.join(ROOT, 'out', 'hud.json'), 'w'), indent=1)
    p = os.path.join(ROOT, 'docs', 'SCRIPT_HUD.md'); t = open(p, encoding='utf-8').read() if os.path.exists(p) else '# mg_coldfront HUD\n\n<!-- HUD-CONTRACT-BEGIN -->\n<!-- HUD-CONTRACT-END -->\n'
    rows = ['| Id | Kind | Classes | One of | Longest text | What |', '|---|---|---|---|---|---|']
    for (i, kind, cls, swaps, txt, note) in PANELS: rows.append('| %s | %s | %s | %s | %s | %s |' % (' '.join('`%s`' % (i[:-1] + f) for f in FL) if i.endswith('*') else '`%s`' % i, kind, ' '.join('`%s`' % c for c in cls), '; '.join(short(s) for s in swaps), txt or '', note))
    a, b = t.index('<!-- HUD-CONTRACT-BEGIN -->'), t.index('<!-- HUD-CONTRACT-END -->')
    t = t[:a] + '<!-- HUD-CONTRACT-BEGIN -->\n' + 'Written by `tools/cf_hud.py`: %d panels with an id, %d class names.\n\n' % (n_ids, n_cls) + '\n'.join(rows) + '\n' + t[b:]
    open(p, 'w', encoding='utf-8', newline='\n').write(t)


# ================================================================ states: what the script puts on screen, for the gate and the previews
def states():
    on = lambda *c: {'add': list(c)}; tx = lambda s, *c: {'text': s, 'add': list(c)}
    gx = lambda px_: 'x%d' % (round(px_ / SIGHT['STEP']) + SIGHT['NX']); gy = lambda px_: 'y%d' % (round(px_ / SIGHT['STEP']) + SIGHT['NY'])
    base = {'cf_root': on('on'), 'cf_obj': on('show', 'me_w'), 'cf_flag_a': on('own_w', 'c0'), 'cf_flag_b': on('own_w', 'c4', 'by_e'), 'cf_flag_c': on('own_n', 'c6', 'by_w'), 'cf_flag_d': on('own_e', 'c0'), 'cf_flag_e': on('own_e', 'c0'),
            'cf_tk_w': tx('612'), 'cf_tk_e': tx('548'), 'cf_tb_w': on('w14'), 'cf_tb_e': on('w13'), 'cf_clock': tx('17:42')}
    def st(over, **k): d = dict(base); d.update(over); d.update({q: v for q, v in k.items()}); return d
    feed = {'cf_feed_1': tx('EAST: 100 TICKETS LEFT', 'show', 't_e'), 'cf_feed_2': tx('WEST: 100 TICKETS LEFT', 'show', 't_w')}
    foot = {'cf_tag': tx('INFANTRY', 'on'), 'cf_streak': tx('4', 'on')}
    pair = lambda *a: {'_no_overlap': [list(x) for x in a]}
    tank = {'cf_veh': on('show', 'ready'), 'cf_veh_hp': on('w16'), 'cf_veh_reload': on('w20'), 'cf_veh_turret': on('r29'), 'cf_veh_seats': on('s0f'), 'cf_veh_mate': tx('Wolfgang1987'), 'cf_veh_ammo': tx('')}
    def gm(x, y, *c): F = SIGHT['FINE']; a, b = round(x / F), round(y / F); i, j = (a + FINE // 2) // FINE, (b + FINE // 2) // FINE; return {'cf_p_gun': on('show', 'x%d' % (i + SIGHT['NX'])), 'cf_p_gun_y': on('y%d' % (j + SIGHT['NY'])), 'cf_p_gun_f': on('f%d' % ((b - j * FINE + FINE // 2) * FINE + a - i * FINE + FINE // 2), *c)}      # as 72_sight.js does it
    gun = {'cf_gun': on('show', 'g0', 'f2'), 'cf_gun_left': tx('0:43'), 'cf_gun_hp': on('w15'), 'cf_gun_b0': on('w14'), 'cf_gun_b1': on('w20'), 'cf_gun_b2': on('w8')}
    return {
        'briefing': st({'cf_clock': tx('0:12'), 'cf_brief': on('show', 'k0', 'at_b', 'cw'), 'cf_brief_class': tx('INFANTRY'), 'cf_brief_gun': tx('G3A3'), 'cf_brief_count': tx('12'), 'cf_brief_n1': tx(''), 'cf_brief_n2': tx('5/5', 'full'), 'cf_brief_n4': tx('0/4'), 'cf_brief_n3': tx('2/4'),
                        'cf_sp_a': on('open'), 'cf_sp_b': on('open'), 'cf_ann': on('show', 'k_round', 'n0'), 'cf_ann_title': tx('ROUND 1'), 'cf_ann_sub': tx('WEST 0 : 0 EAST'), 'cf_toast': on('show', 'n0'), 'cf_toast_text': tx('SNIPER FULL')},
                       **pair(('cf_ann', 'cf_brief'), ('cf_brief', 'cf_toast'), ('cf_ann', 'cf_obj'))),
        'briefing_support': st({'cf_obj': on('show', 'me_e'), 'cf_brief': on('show', 'k2', 'at_base', 'ce'), 'cf_brief_class': tx('SUPPORT'), 'cf_brief_gun': tx('PK'), 'cf_brief_count': tx('3'), 'cf_brief_n2': tx('1/5'), 'cf_brief_n3': tx('3/4'), 'cf_brief_n4': tx('1/4'), 'cf_brief_does': tx('F  AMMO CRATE'), 'cf_sp_d': on('open')}),
        'infantry': st(dict(feed, **foot, **{'cf_flag_c': on('own_n', 'c6', 'by_w', 'here'), 'cf_cap': on('show', 'lc', 'own_n', 'by_w'), 'cf_cap_bar': on('w12'), 'cf_prompt': on('show'), 'cf_prompt_key': tx('E'), 'cf_prompt_text': tx('(HOLD)  SABOTAGE'),
                                             'cf_toast': on('show', 'n0'), 'cf_toast_text': tx('F  GRENADES')}), **pair(('cf_cap', 'cf_obj'), ('cf_prompt', 'cf_toast'), ('cf_tag', 'cf_streak'))),
        'contested': st(dict(foot, **{'cf_flag_c': on('own_e', 'c3', 'by_w', 'here', 'contest'), 'cf_cap': on('show', 'lc', 'own_e', 'by_w', 'contest'), 'cf_cap_bar': on('w6'), 'cf_ann': on('show', 'k_warn', 'solo', 'n1'), 'cf_ann_title': tx('LOSING TICKETS'), 'cf_ann_sub': tx(''),
                                      'cf_tk_w': tx('412', 'bleed'), 'cf_hold': on('show'), 'cf_hold_text': tx('REPAIR'), 'cf_hold_bar': on('w13'), 'cf_air': on('air_e', 'call'), 'cf_arc_1': on('show', 'a_shell', 'a8')}), **pair(('cf_ann', 'cf_cap'), ('cf_hold', 'cf_ann'))),
        'small_battle': st(dict(foot, **{'cf_flag_a': on('locked'), 'cf_flag_e': on('locked'), 'cf_ann': on('show', 'k_good', 'solo', 'n0'), 'cf_ann_title': tx('C TAKEN'), 'cf_flag_c': on('own_w', 'c0', 'here')})),
        'tank_driver': st(dict(tank, **gm(94, 22), **{'cf_arc_1': on('show', 'a_tank', 'a16')}), **pair(('cf_veh', 'cf_toast'),)),
        'tank_on_aim': st(dict(tank, **gm(2, 0))),
        'bike_driver': st(dict(tank, **{'cf_veh': on('show', 'bike'), 'cf_veh_reload': on('w0'), 'cf_veh_mate': tx('Wolfgang1987')})),
        'bike_passenger': st(dict(tank, **{'cf_veh': on('show', 'bike', 'gun'), 'cf_veh_reload': on('w9'), 'cf_veh_seats': on('s1f'), 'cf_veh_ammo': tx('25')})),
        'tank_loads': st(dict(tank, **gm(38, -10, 'load'), **{'cf_veh': on('show'), 'cf_veh_reload': on('w7')})),
        'tank_plain': st(dict(tank, **gm(62, 8), **{'cf_xh': on('show', 'x_plain')})),
        'tank_key': st(dict(tank, **gm(2, 2), **{'cf_hold': on('show'), 'cf_hold_text': tx('ROOF GUN'), 'cf_hold_bar': on('w13')}), **pair(('cf_hold', 'cf_veh'),)),
        'tank_hurt': st(dict(tank, **{'cf_veh': on('show', 'limp', 'low'), 'cf_veh_hp': on('w5'), 'cf_veh_reload': on('w7'), 'cf_veh_turret': on('r10'), 'cf_veh_seats': on('s0e'), 'cf_veh_mate': tx(''), 'cf_p_gun': on('show', gx(-SIGHT['EDGE_X'])), 'cf_p_gun_y': on(gy(60), 'd4'),
                                      'cf_arc_1': on('show', 'a_shell', 'a6'), 'cf_arc_2': on('show', 'a_tank', 'a12')})),
        'tank_roof': st(dict(tank, **{'cf_veh_seats': on('s1f'), 'cf_veh_ammo': tx('140'), 'cf_veh_reload': on('w9'), 'cf_veh': on('show'), 'cf_xh': on('show', 'x_hot'), 'cf_xh_heat': on('w15')})),
        'gunship_25': st(gun), 'gunship_40': st(dict(gun, **{'cf_gun': on('show', 'g1', 'f1'), 'cf_gun_b1': on('w6'), 'cf_gun_left': tx('0:21')})),
        'gunship_105': st(dict(gun, **{'cf_gun': on('show', 'g2', 'f1', 'warn', 'short'), 'cf_gun_left': tx('0:08'), 'cf_gun_hp': on('w6'), 'cf_gun_b0': on('w20'), 'cf_gun_b2': on('w20'), 'cf_arc_1': on('show', 'a_missile', 'a18')})),
        'gunship_limit': st(dict(gun, **{'cf_gun': on('show', 'g0', 'f0', 'limit')})),
        'launcher_seek': st(dict(foot, **{'cf_ring': on('show', 'l_seek', 'q6'), 'cf_p_lock': on('show', gx(48)), 'cf_p_lock_y': on(gy(-36), 'l_seek'), 'cf_air': on('air_e')})),
        'launcher_lock': st(dict(foot, **{'cf_ring': on('show', 'l_lock'), 'cf_p_lock': on('show', gx(24)), 'cf_p_lock_y': on(gy(-24), 'l_lock'), 'cf_air': on('air_e')}), **pair(('cf_ring', 'cf_toast'),)),
        'launcher_at': st(dict(foot, **{'cf_xh': on('show', 'x_tube')})),
        'aa_gun': st({'cf_xh': on('show', 'x_show'), 'cf_xh_heat': on('w8'), 'cf_p_gun': on('show', gx(-12)), 'cf_p_gun_y': on(gy(12)), 'cf_p_lead': on('show', gx(108)), 'cf_p_lead_y': on(gy(-60)), 'cf_air': on('air_e')}),
        'end': {'cf_root': on('on'), 'cf_end': on('show', 'win_w'), 'cf_end_title': tx('WEST WINS'), 'cf_end_sub': tx('EAST 0 : 212 WEST'), 'cf_end_me': tx('YOU  24 KILLS  5 FLAGS'),
                **{('cf_end_%d' % (i + 1)): tx(n, 't_' + s) for i, (n, s, k, f) in enumerate(TOP)}, **{('cf_end_k%d' % (i + 1)): tx(t[2]) for i, t in enumerate(TOP)}, **{('cf_end_f%d' % (i + 1)): tx(t[3]) for i, t in enumerate(TOP)}},
        'longest': dict({i: {'text': e['text'], 'add': ['show'] if 'show' in e['cls'] and i in ('cf_toast', 'cf_ann', 'cf_brief', 'cf_feed_1', 'cf_feed_2', 'cf_feed_3', 'cf_prompt', 'cf_obj') else ['on'] if i in ('cf_root', 'cf_streak') else []} for i, e in expand().items() if e['text'] or 'show' in e['cls'] or i == 'cf_root'}, _hide=1),
        'longest_seat': {i: {'text': e['text'], 'add': ['show'] if i in ('cf_hold', 'cf_veh', 'cf_end') else ['on'] if i == 'cf_root' else []} for i, e in expand().items() if (e['text'] and re.match('cf_(hold|veh|end)', i)) or i in ('cf_hold', 'cf_veh', 'cf_end', 'cf_root')},
        'longest_gun': {'cf_root': on('on'), 'cf_gun': on('show', 'g2', 'f2'), 'cf_gun_left': tx('1:00')},
    }


TOP = [('skink52', 'w', '24', '5'), ('Oberfeldwebel Schmid', 'e', '21', '4'), ('Maru', 'w', '19', '2'), ('Bot Wesley', 'e', '15', '3'), ('Bot Kyle', 'w', '14', '1')]


# ================================================================ previews: hud_check's layout, plus rotation, soft scaling and a DIN-like stand-in for Stratum2
class View(hud_check.Hud):
    def draw(self, items, img_):
        for it in items:
            if {'Feed', 'Tag', 'Streak'} & set(it[0].cls) and it[0].text:         # hud_check has no padding: the picture first, then the text 16 px in
                k, t = it[0], it[0].text; k.text = ''; super().draw([it], img_); k.text = t; tag = 'Feed' not in it[0].cls
                super().draw([(k, it[1] + 12 * tag, it[2] + 1 + 3 * tag, it[3] - (24 if tag else 16), *it[4:7], {a: b for a, b in it[7].items() if a != 'background-image'})], img_); continue
            m = re.search(r'rotateZ\((-?[\d.]+)deg', it[7].get('transform', ''))
            if not m or float(m.group(1)) == 0 or it[6] <= 0.01: super().draw([it], img_); continue
            l = Image.new('RGBA', img_.size, (0, 0, 0, 0)); super().draw([it], l); x, y, w, h = it[1:5]
            img_.alpha_composite(l.rotate(-float(m.group(1)), resample=Image.BICUBIC, center=(x + w / 2, y + h / 2)))


def previews(xp, cp, out, st, bgdir):
    od = os.path.join(ROOT, 'out', 'hud'); os.makedirs(od, exist_ok=True)
    for f in glob.glob(os.path.join(od, '*.png')): os.remove(f)
    old = Image.NEAREST; Image.NEAREST = Image.LANCZOS; cache = {}
    def lf(fam, size):
        if size not in cache: cache[size] = font(size, 'SemiBold SemiCondensed', LIVE_TTF)
        return cache[size]
    keep = hud_check.label_font; hud_check.label_font = lf
    v = View(xp, cp, os.path.join(out, 'panorama/images')); bg = {}
    for k, pat in (('eye', '*eye_m1690*.png'), ('dark', '*eye_m420*.png'), ('gs', '*gunship_200_40*.png')):
        g = glob.glob(os.path.join(bgdir, pat)) if bgdir else []; bg[k] = g[0] if g else None
    for name, s in st.items():
        if name.startswith('longest'): continue
        b = bg['gs'] if name.startswith('gunship') else bg['dark'] if name in ('tank_hurt', 'briefing_support', 'small_battle', 'launcher_at') else bg['eye']
        for W, suf in ((1920, ''), (1440, '_43')):
            v.reset(); v.apply(s, st); v.render(W, b).convert('RGB').save(os.path.join(od, name + suf + '.png'))
    Image.NEAREST = old; hud_check.label_font = keep; return od


def main(argv):
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    args = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in ('--slides', '--bg'))]
    out = args[0] if args else os.path.join(ROOT, 'out', 'addon')
    xp, cp, D = build(out, '--no-art' not in argv, int(opt('--slides', 0)))
    bad, n_ids, n_cls = problems(xp, cp, D, out)
    for b in bad: print('HUD:', b)
    if not bad: write_docs(n_ids, n_cls)
    st = {k: {q: v for q, v in s.items() if q != '_hide'} for k, s in states().items()}; sp = os.path.join(ROOT, 'out', 'hud_states.json'); json.dump(st, open(sp, 'w'), indent=1)
    print('hud: %d ids, %d switched classes, %d css rules, %d pictures (%d KB)' % (n_ids, n_cls, open(cp, encoding='utf-8').read().count('{'), len(os.listdir(D)), sum(os.path.getsize(os.path.join(D, f)) for f in os.listdir(D)) // 1024))
    rc = 0
    if '--no-check' not in argv: rc = subprocess.call([sys.executable, '-I', os.path.join(CREATE, 'hud_check.py'), '--addon', out, '--name', NAME, '--states', sp, '--check-widths', '1440,1920,2333', '--text-fit', '--covers', 'team-counter=cf_obj'] + (['--label-font', 'Noto Sans JP=' + LIVE_TTF] if os.path.exists(LIVE_TTF) else []))
    if '--no-pictures' not in argv: print('previews: ' + previews(xp, cp, out, st, opt('--bg', 'D:/work/warfare3/design/combined')))
    sys.exit(1 if bad or rc else 0)


if __name__ == '__main__': main(sys.argv[1:])
