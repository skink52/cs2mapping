"""The briefing room's big board: how the round is won, what kills unlock, which roles there are, painted on dark boards. AI-generated (Claude) for skink52.
usage: python tools/room_board.py [--out out/addon]      writes materials/tw/briefing_banner_color.png (4096 x 968; the two .vmat files that show it stay as they are)
The board is 1100 x 260 units (the team menu's camera sees it from x -488 on), so 3.72 pixels a unit. Letters are at least 11 units high (the small print 7.6): readable from the last row of the room (about 1,000 units away). Numbers come from src/modules/00_config.js: change them here too.
Seeded: the same command gives the same picture."""
import argparse, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); W, H, S = 4096, 968, 4096 / 1100.
F = {'title': ['C:/Windows/Fonts/ROCKEB.TTF', 'C:/Windows/Fonts/georgiab.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'], 'head': ['C:/Windows/Fonts/ROCKB.TTF', 'C:/Windows/Fonts/georgiab.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'],
     'text': ['C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']}
CREAM, GOLD, SAND, LIGHT, GREEN, RED = (240, 229, 199), (232, 184, 88), (190, 178, 150), (206, 195, 166), (142, 200, 138), (206, 92, 62)
TITLE = 'TRENCH WARFARE'; WIN = 'VICTORY POINTS WIN THE ROUND'; WIN2 = 'First side to the target wins, or the side ahead when time runs out.'
COLS = [(-478, 'EARN VICTORY POINTS', [('RAID THE ENEMY TRENCH', '1 every 4 seconds a man holds it'), ('KILL', '1 each, 3 for an aircraft'), ('SABOTAGE A MORTAR', '5. Hold E at the tube')]),
        (-128, 'EARN UPGRADES', [('RIFLEMAN, 3 KILLS IN ONE LIFE', 'Self-loading rifle. SHIFT+E swaps'), ('MORTAR, 2 KILLS IN ONE LIFE', 'Gas shell at the ammo box'), ('SHOP', 'Kills and raids earn credits*')]),
        (222, 'OPEN NEW GROUND', [('THE WOOD, NORTH', '15 kills or 2 minutes'), ('THE MINES, SOUTH', '20 kills or 2.5 minutes')])]


def font(kind, cap):
    """the font at a capital height of `cap` units"""
    p = next((q for q in F[kind] if os.path.isfile(q)), None)
    if not p: sys.exit('room_board: no font for %s' % kind)
    f = ImageFont.truetype(p, 200); b = f.getbbox('H'); return ImageFont.truetype(p, max(8, round(200 * cap * S / (b[3] - b[1]))))


def noise(r, w, h, cx, cy):
    a = Image.fromarray((r.random((max(2, h // cy + 2), max(2, w // cx + 2))) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC); return np.asarray(a, np.float32) / 255 - .5


def boards(r):
    """seven dark painted boards lying across, with grain, joints, nails and rubbed places"""
    v = np.zeros((H, W), np.float32); n = 7; hh = H / n
    for i in range(n):
        y0, y1 = round(i * hh), round((i + 1) * hh); h = y1 - y0
        g = noise(r, W, h, 340, 5) * .55 + noise(r, W, h, 120, 2) * .5 + noise(r, W, h, 900, 40) * .8; v[y0:y1] = 1 + .16 * g + r.uniform(-.07, .07)
        e = np.minimum(np.arange(h), h - 1 - np.arange(h)); v[y0:y1] *= (1 - .75 * np.exp(-(e / 2.6) ** 2))[:, None]; v[y0:y1] *= (1 + .16 * np.exp(-((np.arange(h) - 7) / 3.) ** 2))[:, None]
    im = np.stack([v * c for c in (34., 33., 28.)], 2); rub = np.clip(noise(r, W, H, 260, 90) + noise(r, W, H, 60, 14) * .5 - .32, 0, 1)[..., None]; im += rub * np.array([70., 58., 42.])
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for i in range(n):
        for x in (46, W // 3, 2 * W // 3, W - 46):
            for k in (.24, .76): y = (i + k) * hh + r.uniform(-4, 4); X = x + r.uniform(-6, 6); d.ellipse((X - 6, y - 6, X + 6, y + 6), fill=(18, 16, 13)); d.ellipse((X - 5, y - 5, X + 2, y + 2), fill=(66, 58, 48))
    return im


def picture():
    r = np.random.default_rng(1917); im = boards(r); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); X = lambda x: (x + 550) * S; Y = lambda z: (260 - z) * S; over = []
    def text(x, z, t, kind, cap, col, a='l', wide=1e9):
        """capitals stand on height z (units over the board's lower edge)"""
        f = font(kind, cap); w = d.textlength(t, font=f)
        if w > wide * S: over.append('%s: %.0f of %.0f units' % (t, w / S, wide))
        d.text((X(x) - (w / 2 if a == 'm' else 0), Y(z)), t, font=f, fill=col + (255,), anchor='ls'); return w / S
    def bar(x0, x1, z, h, col): d.rectangle((X(x0), Y(z + h / 2), X(x1), Y(z - h / 2)), fill=col + (255,))
    for k, w in ((9, 2.2), (13.5, .7)): d.rectangle((k * S, k * S, W - k * S, H - k * S), outline=SAND + (255,), width=round(w * S))
    w = text(0, 210, TITLE, 'title', 27, CREAM, 'm')
    for s in (-1, 1): bar(*sorted((s * (w / 2 + 16), s * 512)), 226, 1.8, GOLD); bar(*sorted((s * (w / 2 + 16), s * 512)), 220.5, .8, GOLD)
    text(0, 183, WIN, 'head', 15, GOLD, 'm'); text(0, 164.5, WIN2, 'text', 10.2, CREAM, 'm', 1000); bar(-512, 512, 155, .9, SAND)
    for x, h, rows in COLS:
        bar(x, x + 7, 142.5, 13, RED); text(x + 13, 136, h, 'head', 14, GOLD, wide=335); z = 119
        for a, b in rows: text(x + 13, z, a, 'text', 11, CREAM, wide=335); text(x + 13, z - 15.2, b, 'text', 11, LIGHT, wide=335); z -= 33.2
    for x in (-142, 208): d.rectangle((X(x), Y(148), X(x + .8), Y(36)), fill=SAND + (150,))
    x = 235; z = 52.6
    for t, c, g in (('!INFANTRY', GREEN, 10), ('!MORTAR', GREEN, 10), ('!AIR', GREEN, 0)): x += text(x, z, t, 'text', 11, c) + g
    x = 235
    for t, c, g in (('Pick a role.', LIGHT, 12), ('!ROLES', GREEN, 6), ('who is where', LIGHT, 0)): x += text(x, 37.4, t, 'text', 11, c) + g
    bar(-512, 512, 29.6, .9, SAND); text(-478, 18, '* where the server runs a shop', 'text', 7.6, SAND); text(0, 18, 'CREATED FOR SLIME SERVERS', 'text', 8.4, SAND, 'm'); f = font('text', 8.4); t = 'DISCORD.GG/SLIMESERVERS'; text(505 - d.textlength(t, font=f) / S, 18, t, 'text', 8.4, GREEN)
    if over: sys.exit('room_board: too wide: ' + '; '.join(over))
    A = np.asarray(lay, np.float32); a = A[..., 3] / 255; grain = noise(r, W, H, 110, 7) * .7 + noise(r, W, H, 16, 12) * .7 + noise(r, W, H, 420, 160) * .8; wear = np.clip(1 - np.clip(grain - .56, 0, 1) * 1.4, .8, 1) * (1 + .10 * noise(r, W, H, 200, 7)); a = np.clip(a * wear, 0, 1)
    sh = np.asarray(lay.getchannel('A').filter(ImageFilter.GaussianBlur(4)), np.float32) / 255; B = np.asarray(im, np.float32) * (1 - .45 * np.roll(sh, (4, 3), (0, 1)))[..., None]
    return Image.fromarray(np.clip(B * (1 - a[..., None]) + A[..., :3] * a[..., None], 0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--out', default=os.path.join(HERE, '..', 'out', 'addon')); a = ap.parse_args(); p = os.path.join(a.out, 'materials', 'tw', 'briefing_banner_color.png'); os.makedirs(os.path.dirname(p), exist_ok=True); picture().save(p); print('board %d x %d -> %s' % (W, H, os.path.normpath(p)))


if __name__ == '__main__': main()
