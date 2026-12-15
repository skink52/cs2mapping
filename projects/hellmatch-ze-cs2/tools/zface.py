"""Zombie status-bar face: a horned demon mask in the Doom palette, drawn in the STFST* face format.

Writes art/zface/<NAME>.png (RGBA, every opaque pixel an exact Doom/Freedoom PLAYPAL colour, 24x29 like STFST00,
drawn with STFST00's offsets) for the 11 frames tools/hud.py appends as .Face.f42 .. .Face.f52:
  STZMSK0..4  the mask at pain level 0..4 (0 = full health, 4 = near death: cracked, bloodied, darker)
  STZRAG0..4  the same five pain levels hit/enraged (eyes flaring, jaw dropped in a snarl)
  STZDEAD0    dead: the mask split down the middle, the eyes gone dark
Deterministic: hand-drawn templates + damage overlays, no randomness.

  python tools/zface.py            write the PNGs
  python tools/zface.py --preview  also write out/preview_zface.png (all frames 1x and 6x, two on the status bar)
"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
import assets

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
ART = os.path.join(ROOT, 'art', 'zface')
W, H = 24, 29
DEAD_H = 30   # the dead mask's right half has slipped a pixel (STFDEAD0 is taller too)
NAMES = ['STZMSK%d' % i for i in range(5)] + ['STZRAG%d' % i for i in range(5)] + ['STZDEAD0']

# ---------------------------------------------------------------- tones -> exact palette entries
PAL = assets.PAL.astype(int)
def pidx(rgb):
    d = ((PAL - np.array(rgb)) ** 2).sum(1)
    return int(d.argmin())
TONE_RGB = {
    'K': (31, 0, 0),        # outline
    '1': (67, 0, 0),        # skin, deepest shadow
    '2': (107, 23, 11),
    '3': (147, 55, 31),
    '4': (187, 95, 59),
    '5': (223, 143, 99),    # skin highlight
    'h': (47, 27, 11),      # horn, dark
    'H': (107, 71, 39),
    'G': (163, 107, 63),
    'I': (223, 191, 143),   # horn, light
    'e': (0, 0, 0),         # eye socket / nostril
    'y': (203, 87, 7),      # eye glow, outer
    'Y': (255, 219, 35),    # eye glow
    'W': (255, 255, 175),   # eye, white-hot
    'm': (43, 0, 0),        # mouth interior
    'n': (83, 7, 7),        # tongue / mouth interior lit
    't': (143, 135, 111),   # tooth, shade
    'T': (231, 223, 195),   # tooth, light
    'b': (215, 0, 0),       # fresh blood
    'B': (139, 0, 0),       # blood
    'd': (103, 0, 0),       # dark blood
    'c': (0, 0, 0),         # crack
}
TONE = {k: pidx(v) for k, v in TONE_RGB.items()}
# one step darker for the dying levels
DARKER = {'5': '4', '4': '3', '3': '2', 'I': 'G', 'G': 'H', 'T': 't'}
BRUISE = {'5': '4', '4': '3'}
# dimmed eyes (dead)
DIMEYES = {'W': '3', 'Y': '2', 'y': '1'}

def mirror(half):
    """12-wide left halves -> 24-wide rows (the right half mirrored)"""
    out = []
    for r in half:
        assert len(r) == 12, r
        out.append(r + r[::-1])
    return out

# ---------------------------------------------------------------- the mask (left half, mirrored)
# light from above / front; brow overhangs the eyes; ram-ish horns sweep up from the temples
CALM = mirror([
    #0123456789AB
    '.K..........',  # 0
    'KIK.........',  # 1
    'KIGK........',  # 2
    'KGIHK.......',  # 3
    'KHGIHK......',  # 4
    'KhHGIHK...KK',  # 5
    '.KhHGIHKKK34',  # 6
    '.KhhHGIH2334',  # 7
    '..KhhHGh2345',  # 8
    '..K1hhh22345',  # 9
    '..K12h244455',  # 10 brow ridge
    '..K1234443KK',  # 11
    '.K11Ke11eK13',  # 12 brow shadow, eye top
    '.K12eyYyeK13',  # 13 eye
    '.K23eeyYWe24',  # 14 eye, inner corner low (angry slant)
    '.K234eeee124',  # 15
    '.K2453212134',  # 16 cheekbone
    '.K1344321Ke3',  # 17 nostril
    '..K12321111e',  # 18
    '..K1KKmmmmmm',  # 19 lip
    '..K1mTTtTTtT',  # 20 upper teeth
    '..K1mTtmmtmm',  # 21 fang
    '..K1mtmmnnnn',  # 22
    '..K2mmmmtmTt',  # 23 lower teeth
    '...K1mTtTTtT',  # 24
    '...K21KKKKKK',  # 25
    '....K1233333',  # 26 chin
    '.....K123333',  # 27
    '......KKKKKK',  # 28
])
# enraged: brows crushed down, eyes blaze, jaw dropped in a snarl, fangs out
RAGE = mirror([
    #0123456789AB
    '.K..........',  # 0
    'KIK.........',  # 1
    'KIGK........',  # 2
    'KGIHK.......',  # 3
    'KHGIHK......',  # 4
    'KhHGIHK...KK',  # 5
    '.KhHGIHKKK34',  # 6
    '.KhhHGIH2334',  # 7
    '..KhhHGh2344',  # 8
    '..K1hhh23434',  # 9  furrowed
    '..K12h444K24',  # 10
    '..K1244KK113',  # 11 brows crushed down
    '.K11KyyKyyK1',  # 12 eye flare above
    '.K12yYWWYyK2',  # 13 blazing eye
    '.K23eyYWWye3',  # 14
    '.K234eyyye14',  # 15
    '.K2453212134',  # 16
    '.K1344321Ke3',  # 17 nostril (flared)
    '..K1232KKKKe',  # 18 snarl: lip pulled up
    '..K1KmmTTtTT',  # 19 upper teeth
    '..K1mTTtmmTm',  # 20 fang
    '..K1mTmmmnnn',  # 21 fang tip
    '..K1mmmnnnnn',  # 22 open mouth
    '..K1mmmnnnnn',  # 23
    '..K2mTmmmmTm',  # 24 lower fangs
    '...K1TTtTTtT',  # 25 lower teeth
    '...K1KKKKKKK',  # 26
    '....K1233333',  # 27 chin
    '.....KKKKKKK',  # 28
])

# damage overlays (24 wide; '.' keeps the pixel, 'x' cuts it away); cumulative: level n gets every overlay <= n
DAMAGE = {
1: [
    '........................',  # 0
    '........................',
    '........................',
    '........................',
    '........................',
    '........................',  # 5
    '.............c..........',
    '.............c..........',
    '............c...........',
    '............c...........',
    '.............c..........',  # 10
    '........................',
    '........................',
    '........................',
    '........................',
    '................d.......',  # 15
    '................d.......',
    '........................',
    '........................',
    '........................',
    '........................',  # 20
    '........................',
    '........................',
    '........................',
    '........................',
    '........................',  # 25
    '........................',
    '........................',
    '........................',
],
2: [
    '........................',  # 0
    '........................',
    '........................',
    '........................',
    '........................',
    '........................',  # 5
    '..........c.............',
    '..........c.............',
    '...........c............',
    '........................',
    '........................',  # 10
    '........................',
    '........................',
    '........................',
    '.......B................',
    '.......bB...........c...',  # 15
    '.......Bd..........c....',
    '.......d...........c....',
    '...................dc...',
    '...................d....',
    '........................',  # 20
    '........................',
    '........................',
    '........................',
    '........................',
    '........................',  # 25
    '........................',
    '........................',
    '........................',
],
3: [
    'xx......................',  # 0  left horn tip snapped
    'xxx.....................',
    'xxxx....................',
    'KcK.....................',
    '........................',
    '........................',  # 5
    '........................',
    '........................',
    '................c.......',
    '.............c.c........',
    '..............c.........',  # 10
    '...BbB..................',
    '...Bd...................',
    '...d.............B......',
    '...d.............bB.....',
    '...d..............d.....',  # 15
    '..................d.....',
    '..................B.....',
    '......c.................',
    '.....c..................',
    '........................',  # 20
    '........................',
    '........................',
    '........................',
    '......................dd',
    '........................',  # 25
    '........................',
    '........c...............',
    '........................',
],
4: [
    '......................xx',  # 0  right horn snapped off at the curve
    '.....................xxx',
    '....................xxxx',
    '...................xxxxx',
    '..................xKKxxx',
    '..................KccKKx',  # 5
    '........c...............',
    '.........c..............',
    '.........c.......d......',
    '........c........B......',
    '........c.......Bb......',  # 10
    '.......c.........d......',
    '........................',
    '........................',
    '....................d...',
    '....................B...',  # 15
    '.....c.............Bb...',
    '......c.............d...',
    '........................',
    '...................d....',
    '........................',  # 20
    '........................',
    '........................',
    '........................',
    '.....dd.................',
    '......B.................',  # 25
    '.......B.......c........',
    '........................',
    '........................',
],
}

def overlay(rows, ov):
    out = [list(r) for r in rows]
    for y, r in enumerate(ov):
        assert len(r) == W, (y, r)
        for x, ch in enumerate(r):
            if ch == '.': continue
            cur = out[y][x]
            if ch == 'x': out[y][x] = '.'
            elif cur == '.': continue                 # blood and cracks only land on the mask
            elif ch == 'c' and cur in 'eYWym': continue   # a crack does not show in a hole
            else: out[y][x] = ch
    return [''.join(r) for r in out]

def remap(rows, table, region=None):
    out = []
    for y, r in enumerate(rows):
        out.append(''.join(table.get(ch, ch) if (region is None or region(y, x)) else ch for x, ch in enumerate(r)))
    return out

def frame_rows(base, pain):
    rows = list(base)
    for lvl in range(1, pain + 1):
        rows = overlay(rows, DAMAGE[lvl])
    if pain >= 3:   # bruised: the lower right of the face goes a step darker
        rows = remap(rows, BRUISE, lambda y, x: y >= 15 and x >= 13)
    if pain >= 4:   # near death: all of it a step darker, the left eye guttering
        rows = remap(rows, DARKER)
        rows = remap(rows, {'W': 'Y', 'Y': 'y'}, lambda y, x: x < 12)
    return rows

def dead_rows():
    rows = frame_rows(CALM, 2)
    rows = overlay(rows, [r if y < 4 else '.' * W for y, r in enumerate(DAMAGE[3])])   # the snapped horn tip
    rows = remap(rows, DARKER)
    rows = remap(rows, {'W': '1', 'Y': 'e', 'y': 'e', 'b': 'B', 'B': 'd'})   # the fire has gone out of the eyes
    # split along a jagged line down the middle: the right half slips down 2 and out 1
    crack = [11, 12, 12, 11, 11, 12, 12, 13, 12, 11, 11, 12, 13, 12, 12, 11, 11, 12, 12, 13, 12, 12, 11, 12, 12, 11, 12, 12, 11]
    out = [['.'] * W for _ in range(DEAD_H)]
    for y in range(H):
        for x in range(W):
            ch = rows[y][x]
            if ch == '.' or x == crack[y]: continue
            ny, nx = (y, x) if x < crack[y] else (y + 1, x + 1)
            if 0 <= ny < DEAD_H and 0 <= nx < W:
                out[ny][nx] = ch
    # dark broken edges along both sides of the split
    for y in range(DEAD_H):
        for x in range(W):
            if out[y][x] == '.' or not 8 <= x <= 15: continue
            if (x > 0 and out[y][x - 1] == '.') or (x < W - 1 and out[y][x + 1] == '.'):
                out[y][x] = 'K'
    return [''.join(r) for r in out]

def rgba(rows):
    a = np.zeros((len(rows), W, 4), np.uint8)
    for y, r in enumerate(rows):
        assert len(r) == W, (y, r)
        for x, ch in enumerate(r):
            if ch == '.': continue
            a[y, x, :3] = assets.PAL[TONE[ch]]; a[y, x, 3] = 255
    return a

def frames():
    """{name: rgba} for the 11 frames, in hud.py's order"""
    out = {}
    for p in range(5): out['STZMSK%d' % p] = rgba(frame_rows(CALM, p))
    for p in range(5): out['STZRAG%d' % p] = rgba(frame_rows(RAGE, p))
    out['STZDEAD0'] = rgba(dead_rows())
    return out

OFFSETS = assets.graphic('STFST00')[1]   # sits exactly where the marine's face sits

def write():
    os.makedirs(ART, exist_ok=True)
    fr = frames()
    for n in NAMES:
        Image.fromarray(fr[n]).save(os.path.join(ART, n.lower() + '.png'))
    return fr

def preview(fr, path):
    S = 6
    crop_x0, crop_x1 = 104, 218
    pad = 4
    cellw, cellh = W * S + 2 * pad, H * S + 2 * pad
    bg = (48, 48, 48)
    sheet_w = max(6 * cellw, 2 * (crop_x1 - crop_x0) * 4 + 30)
    # rows: calm x5 + marine ref, rage x5 + dead, 1x strip, status bar crops
    bar = assets.graphic('STBAR')[0]
    fb = assets.graphic('STFB0')
    barS = 4
    crop_h = bar.shape[0] * barS
    sheet_h = 2 * cellh + 60 + 2 * (crop_h + 8) + 10
    img = np.zeros((sheet_h, sheet_w, 3), np.uint8); img[:] = bg

    def paste(dst, src, x, y):
        h, w = src.shape[:2]
        m = src[..., 3] > 0
        dst[y:y + h, x:x + w][m] = src[..., :dst.shape[2]][m] if dst.shape[2] == 3 else src[m]

    def big(a, s):
        return np.repeat(np.repeat(a, s, 0), s, 1)

    ref = assets.graphic('STFST00')[0]
    for i, n in enumerate(NAMES[:5]): paste(img, big(fr[n], S), i * cellw + pad, pad)
    paste(img, big(ref, S), 5 * cellw + pad, pad)
    for i, n in enumerate(NAMES[5:]): paste(img, big(fr[n], S), i * cellw + pad, cellh + pad)
    # 1x strip (and 2x below it)
    y1 = 2 * cellh + 6
    for i, n in enumerate(NAMES): paste(img, fr[n], 6 + i * 30, y1)
    paste(img, ref, 6 + 11 * 30, y1)
    for i, n in enumerate(NAMES[:6]): paste(img, big(fr[n], 2), 400 + i * 52, y1 - 4) if 400 + i * 52 + 48 < sheet_w else None
    # status bar crops: the marine, calm mask (pain 2), enraged (pain 0), dead
    yb = 2 * cellh + 60
    lo, to = OFFSETS
    def bar_with(face, colour=(60, 122, 40)):
        b = bar[..., :3].copy().astype(float)
        # player colour box at 55% (hud.py .FaceB: 35x31 at 143,1)
        b[1:32, 143:178] = b[1:32, 143:178] * 0.45 + np.array(colour) * 0.55
        b = b.astype(np.uint8)
        b4 = np.dstack([b, np.full(b.shape[:2], 255, np.uint8)])
        paste(b4, face, 143 - lo, 0 - to)
        return b4[:, crop_x0:crop_x1]
    x = 6
    for face, col in ((ref, (60, 122, 40)), (fr['STZMSK2'], (60, 122, 40)), (fr['STZRAG0'], (230, 30, 30)), (fr['STZDEAD0'], (60, 90, 255))):
        c = big(bar_with(face, col), barS)
        if x + c.shape[1] > sheet_w: x = 6; yb += crop_h + 8
        paste(img, c, x, yb); x += c.shape[1] + 8
    Image.fromarray(img).save(path)

if __name__ == '__main__':
    fr = write()
    print('wrote %d frames to %s' % (len(fr), ART))
    if '--preview' in sys.argv:
        p = os.path.join(ROOT, 'out', 'preview_zface.png')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        preview(fr, p)
        print('preview', p)
