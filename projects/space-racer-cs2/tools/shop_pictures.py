"""Shop pictures of the car colours (docs/SHOP_COLOURS.md): every car in every colour, for a server's shop menu or website.
Rendered from the game's own voxel cars and colour skins (tools/cars.py), so they match what the colour looks like in the race.

usage: SPR_THEME=space|neon|depth python3 -I tools/shop_pictures.py <out_dir> [preview_sheet.png]
writes <out_dir>/<map>/
  cars/<car>_<colour id>.png     256 x 256, transparent: one car in one colour (4 cars x 12 colours)
  colours/<colour id>.png        960 x 300: the four cars in that colour with its name (one picture per shop item)
  sheet.png                      every colour (rows) on every car (columns)
  colours.json                   id, name, side, RGB and the files above, for a shop plugin's config
"""
import os, sys, json
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
import pixfont
import cars as C
from theme import NEON, DEPTH

OUTD = sys.argv[1]
SHEET = sys.argv[2] if len(sys.argv) > 2 else None
MAP = 'mg_depth_racer' if DEPTH else 'mg_neon_racer' if NEON else 'mg_space_racer'
BG = (14, 14, 22, 255)
CELL = 256


def grid(key):
    """the car's voxels as tools/cars.py builds the model (no flames)"""
    L, W, H = C.DIMS[key]
    g = C.Grid(L, W, H)
    C.CARS[key](g, False)
    if NEON: C.neon_edges(g)
    return g


def label(text, scale, color):
    return Image.fromarray(pixfont.render(text, scale=scale, color=color, outline=(0, 0, 0)), 'RGBA')


def main():
    root = os.path.join(OUTD, MAP)
    for d in ('cars', 'colours'): os.makedirs(os.path.join(root, d), exist_ok=True)
    grids = {key: grid(key) for key in C.CARS}
    index, rows = [], []
    for side in ('t', 'ct'):
        for k, (sid, name) in enumerate(C.SHADES[side]):
            pics = []
            for key in C.CARS:
                im = C.render_voxels(grids[key], C.palette(*C.SKINS[sid]), size=CELL, az=205, el=22, fill=0.86, style=key)
                im.save(os.path.join(root, 'cars', '%s_%s.png' % (key, sid)), optimize=True)
                pics.append(im)
            rgb = list(C.SKINS[sid][0])
            # the shop item card: the colour's name, its swatch, and the four cars
            card = Image.new('RGBA', (960, 300), BG)
            for i, im in enumerate(pics): card.alpha_composite(im.resize((240, 240), Image.LANCZOS), (i * 240, 56))
            card.paste(Image.new('RGBA', (28, 28), tuple(rgb) + (255,)), (16, 14))
            card.alpha_composite(label(name + ('  (FREE)' if k == 0 else ''), 3, (240, 240, 250)), (56, 16))
            side_txt = label(('T SIDE' if side == 't' else 'CT SIDE'), 2, (200, 200, 210))
            card.alpha_composite(side_txt, (960 - side_txt.width - 16, 22))
            card.save(os.path.join(root, 'colours', sid + '.png'), optimize=True)
            rows.append((sid, name, pics))
            index.append(dict(id=sid, name=name.title(), side=side.upper(), order=k + 1, free=k == 0, rgb=rgb,
                              card='colours/%s.png' % sid, cars={key: 'cars/%s_%s.png' % (key, sid) for key in C.CARS}))
    # the sheet: a row per colour, a column per car
    cs, lw, top = 160, 220, 40
    sheet = Image.new('RGBA', (lw + cs * len(C.CARS), top + cs * len(rows)), BG)
    for i, key in enumerate(C.CARS): sheet.alpha_composite(label(key.upper(), 2, (255, 220, 90)), (lw + i * cs + 12, 12))
    for r, (sid, name, pics) in enumerate(rows):
        y = top + r * cs
        sheet.alpha_composite(label(name, 2, (240, 240, 250)), (12, y + cs // 2 - 16))
        sheet.alpha_composite(label(sid, 1, (170, 170, 185)), (12, y + cs // 2 + 6))
        for i, im in enumerate(pics): sheet.alpha_composite(im.resize((cs, cs), Image.LANCZOS), (lw + i * cs, y))
    sheet.save(os.path.join(root, 'sheet.png'), optimize=True)
    if SHEET: sheet.save(SHEET, optimize=True)
    json.dump(dict(map=MAP, cars=list(C.CARS), colours=index), open(os.path.join(root, 'colours.json'), 'w'), indent=1)
    print('%s: %d car pictures, %d colour cards, sheet -> %s' % (MAP, len(rows) * len(C.CARS), len(rows), root))


if __name__ == '__main__':
    main()
