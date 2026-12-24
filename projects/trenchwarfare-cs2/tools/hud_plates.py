"""Draws the small lettered HUD plates of 24 Dec 2026 (score plank with the timer slot, role card, prompt and message slats, headline, the
intro card's title) into out/hud_art, from where tw_hud.py takes them. AI-generated (Claude) for skink52.

usage: python tools/hud_plates.py --kit <folder with hudkit.py> [--out out/hud_art]
The wood, canvas and lettering code (hudkit.py) is the one the other plates in out/hud_art were drawn with and is kept outside this repo.
Everything is drawn at 2x the size tw_hud.py shows it at (SCORE, STATUS, SLATS, BANNER there) and seeded: the same command gives the same
pictures. The score plank's slot is a real hole: CS2's own clock and round score show through it."""
import argparse, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ap = argparse.ArgumentParser(description='small HUD plates')
ap.add_argument('--kit', required=True); ap.add_argument('--out', default=os.path.join(HERE, '..', 'out', 'hud_art'))
A = ap.parse_args()
sys.path.insert(0, os.path.abspath(A.kit))
from hudkit import *      # noqa: E402,F403  Mat, wood, canvas, fray, ink, bar, box, disc, mask, decal, save, TS, geo, st, G_
import hud_sizes as Z     # noqa: E402

BRASS = (190, 150, 84); CREAM_ = (238, 222, 184); TITLE = (232, 190, 110); INK_ = (28, 24, 19)
os.makedirs(A.out, exist_ok=True)


def lettered(m, text, x, y, cap, col, al='l', track=30, wear=.35):
    """display lettering painted on a plate: cap = height of the capitals, y = baseline"""
    p, wd = TS.line(text, track, .4); s = cap / 1000.; x -= dict(l=0, m=.5, r=1)[al] * wd * s
    k = mask(p, m.w, m.h, s, x, y); ink(m, np.clip(G_(np.roll(k, 2, 0), 1.6) * 1.2, 0, 1) * (1 - k), (14, 11, 8), 'paint', 3, .8, 0); ink(m, k, col, 'paint', 5, .98, wear)
    return wd * s


def nails(m, pts_):
    for x, y in pts_:
        q = disc(m, x, y, 4.2); m.mix((116, 108, 94), q); m.light(G_(q, 1.0) * 5, .16); m.mix((24, 19, 14), np.clip(G_(disc(m, x + 1, y + 1.6, 5.4), 1.2) - q, 0, 1) * .8)


def score():
    """the plank: one board with a slot sawn out of its top edge, painted line around the slot, the side names baked in"""
    W, H = Z.SCORE[0] * 2, Z.SCORE[1] * 2; sw, sd = Z.SLOT[0] * 2, Z.SLOT[1] * 2
    m = wood(W, H, 12, (58, 44, 31), inset=3, plank=0, nails=False)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); hx = sw / 2
    d = np.maximum(np.abs(xx + .5 - W / 2) - hx, yy + .5 - sd) + fbm(H, W, 40, 77, 3) * 1.2      # outside distance to the slot (px)
    m.mix((22, 16, 11), st(9, 0, d) * .75)                                                       # sawn edge, in shadow
    lip = np.exp(-((d - 1.5) / 1.4) ** 2); m.mix((132, 104, 68), lip * .55)
    ln = np.clip(1.3 - np.abs(d - 9), 0, 1) * (yy > 6); ink(m, ln, BRASS, 'paint', 4, .85)
    e = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy)); m.mul(.80 + .20 * st(0, 16, e))
    lettered(m, Z.SIDES[0], 28, sd / 2 + 13 + 4, 26, CREAM_, 'l'); lettered(m, Z.SIDES[1], W - 28, sd / 2 + 13 + 4, 26, CREAM_, 'r')
    ink(m, bar(m, 28, sd + 3, W / 2 - hx - 22, sd + 5) + bar(m, W / 2 + hx + 22, sd + 3, W - 28, sd + 5), BRASS, 'paint', 6, .55)
    nails(m, ((13, 14), (W - 13, 14), (13, H - 14), (W - 13, H - 14)))
    m.a = np.where(m.a > .5, 1., m.a) * np.clip(d + .5, 0, 1)
    save(m, A.out, 'score')


def status():
    W, H = Z.STATUS[0] * 2, Z.STATUS[1] * 2; ry = Z.STATUS_RULE * 2
    m = wood(W, H, 13, (50, 38, 27), inset=3, plank=0, nails=False); ink(m, bar(m, 20, ry, W - 20, ry + 2), BRASS, 'paint', 4, .8); save(m.thin(.93, 8), A.out, 'status')
    for t in ('RIFLEMAN', 'MORTAR CREW', 'PILOT'):
        w, h = Z.ST_WORD[0] * 2, Z.ST_WORD[1] * 2; p, wd = TS.line(t, 30, .4); cap = 29; k = mask(p, w, h, cap / 1000., 2, (h + cap) / 2)
        save(decal(w, h, k, TITLE, 5, wear=.45, shade=3), A.out, 'sw_' + t.lower().replace(' ', '_'))


def slats():
    """prompt (box wood) and message (canvas) in fixed widths, so no picture is ever stretched; the script picks the one the text fits"""
    for i, w in enumerate(Z.SLATS):
        W, H = w * 2, Z.SLAT_H * 2
        m = wood(W, H, 14 + i, (46, 35, 25), inset=3, plank=0, nails=False); nails(m, ((13, H / 2), (W - 13, H / 2))); save(m.thin(.90, 7), A.out, 'prompt_%d' % (i + 1))
        m = canvas(W, H, 25 + i, (46, 39, 27), inset=3, stitch=0, fade=.35); fray(m, 8 + i, 10, 18); m.mul(np.full((H, W), .92, np.float32)); m.thin(.90, 5); save(m, A.out, 'toast_%d' % (i + 1))


def banner():
    W, H = Z.BANNER[0] * 2, Z.BANNER[1] * 2
    m = wood(W, H, 3, (46, 35, 25), inset=4, plank=0, nails=False); ink(m, box(m, 14, 12, W - 14, H - 12, 1.8), (176, 142, 84), 'paint', 4, .8)
    nails(m, ((28, H / 2), (W - 28, H / 2))); save(m.thin(.92, 10), A.out, 'banner')


def intro_title():
    """the first card a player sees, printed on the orders paper like the other iw_ titles"""
    from hud_trench import press
    save(press('TRENCH WARFARE', 940, 84, 62, INK_, 20, 'l', track=22, x=2), A.out, 'iw_trench_warfare')


for f in (score, status, slats, banner, intro_title): f()
for old in ('prompt.png', 'toast.png'):                          # the one-size plates before 24 Dec 2026
    p = os.path.join(A.out, old)
    if os.path.exists(p): os.remove(p)
print('hud plates: score %dx%d with a %dx%d slot, card %dx%d, slats %s, headline %dx%d -> %s' % (*Z.SCORE, *Z.SLOT, *Z.STATUS, '/'.join(map(str, Z.SLATS)), *Z.BANNER, os.path.relpath(A.out, os.path.join(HERE, '..'))))
