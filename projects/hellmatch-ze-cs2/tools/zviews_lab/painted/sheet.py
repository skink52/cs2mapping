"""Review sheets for the painted frames: sheet.png (every frame at 2x over a Freedoom view with PUNGA/PISGA/SHTGA
placed the same way, and a 1x strip of all of them with the references), review_<SPR>.png (each frame at 1x and 3x
beside a Freedoom weapon at 3x) and ingame.png (1920x1080 mocks with the status bar, via zviews.mock_ingame).
Every cell is the whole wide canvas (x -120..440, zviews.WX0..WX1); guides: white = the 4:3 view, magenta = 16:9."""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, TOOLS)
import zviews as ZV  # noqa: E402  (read only: its preview helpers)

VW, VH = ZV.WW, 200          # every frame is shown on the wide canvas (column 0 = screen x ZV.WX0)
REFS = ['PUNGA0', 'PISGA0', 'SHTGA0']
REVIEW_REF = {'ZIMP': 'PUNGB0', 'ZIMF': 'PISGA0', 'ZDMN': 'SHTGA0', 'ZSKL': 'CHGGA0'}


def load(out):
    offs = json.load(open(os.path.join(out, 'offsets.json')))
    full = {}
    for n, (lo, to) in offs.items():
        p = os.path.join(out, n.lower() + '.png')
        if not os.path.exists(p):
            continue
        a = np.array(Image.open(p).convert('RGBA'))
        img = np.zeros((VH, VW, 4), np.uint8)
        x0, y0 = 1 - lo - ZV.WX0, 16 - to
        h, w = a.shape[:2]
        img[y0:y0 + h, x0:x0 + w] = a[:min(h, VH - y0), :min(w, VW - x0)]
        full[n[:-1]] = img
    return full


def make(out, path):
    full = load(out)
    bg = ZV.doom_bg(ZV.WX0, ZV.WX1)
    cells = [(n, ZV.ref_frame(n, wide=True)) for n in REFS] + list(full.items())
    cols, sc, pad = 4, 2, 10
    cw, ch = VW * sc, VH * sc
    rows = 1 + (len(full) + cols - 1) // cols
    strip_h = 2 * (VH + pad)
    sheet = Image.new('RGB', (cols * (cw + pad), rows * (ch + pad) + strip_h), (20, 20, 24))
    dr = ImageDraw.Draw(sheet)
    pos = [(0, 0), (1, 0), (2, 0)] + [(i % cols, 1 + i // cols) for i in range(len(full))]
    for (name, img), (cx, cy) in zip(cells, pos):
        im = Image.fromarray(ZV.composite(bg, img)).resize((cw, ch), Image.NEAREST)
        x, y = cx * (cw + pad), cy * (ch + pad)
        sheet.paste(im, (x, y))
        dr.rectangle((x, y, x + 150, y + 16), fill=(0, 0, 0))
        dr.text((x + 4, y + 3), name + (' Freedoom' if name in REFS else ''), fill=(255, 255, 0))
        ZV.guides(dr, x, y, sc)
    # 1x strip: the refs and every frame at true size
    y = rows * (ch + pad)
    x = 0
    for name, img in cells:
        im = Image.fromarray(ZV.composite(bg, img))
        if x + VW > sheet.size[0]:
            x = 0; y += VH + pad
        sheet.paste(im, (x, y)); x += VW + pad
    sheet.save(path)
    print('sheet', path, sheet.size)
    # per creature review at 3x
    for spr in ('ZIMP', 'ZIMF', 'ZDMN', 'ZSKL'):
        names = [n for n in full if n.startswith(spr)]
        if not names:
            continue
        gap = 8
        W = VW + gap + VW * 3 + gap + VW * 3
        H = len(names) * (VH * 3 + gap)
        rv = Image.new('RGB', (W, H), (20, 20, 24))
        d2 = ImageDraw.Draw(rv)
        for i, n in enumerate(names):
            yy = i * (VH * 3 + gap)
            one = Image.fromarray(ZV.composite(bg, full[n]))
            rv.paste(one, (0, yy))
            rv.paste(one.resize((VW * 3, VH * 3), Image.NEAREST), (VW + gap, yy))
            ref = REVIEW_REF[spr]
            rv.paste(Image.fromarray(ZV.composite(bg, ZV.ref_frame(ref, wide=True))).resize((VW * 3, VH * 3), Image.NEAREST),
                     (VW + gap + VW * 3 + gap, yy))
            d2.text((4, yy + VH + 6), n + '0  1x / 3x', fill=(255, 255, 0))
        rv.save(os.path.join(HERE, 'review_%s.png' % spr))
    if all(k in full for k in ('ZIMPA', 'ZIMFB', 'ZDMNA', 'ZSKLA')):
        ZV.mock_ingame(full, os.path.join(HERE, 'ingame.png'))


if __name__ == '__main__':
    make(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'out'),
         sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'sheet.png'))
