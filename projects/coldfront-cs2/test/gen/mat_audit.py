"""mat_audit.py: every material key of the generator as a picture at its real size, with its mean colour against DESIGN section 12.

  python test/gen/mat_audit.py <out folder> [key key ...] [--own]
sheet_N.jpg = 128 x 128 u of each key at 2 pixels a unit (ruler: 8 u a tick, 72 u bar = a man), far_N.jpg = 1,600 x 1,600 u of it as seen from high up (the repeat shows),
colour.json = mean colour as sRGB hex, target, distance in Lab. Tints: the material's own tint times the vertex tint the ground gives. Reads the install's pak and, with --own, the
folder of our materials (tools/gen/ground_own.py). Flat colour pictures without light: not the look in CS2. AI-generated (Claude) for skink52."""
import json, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [ROOT + '/tools/gen', HERE]
import numpy as np
from PIL import Image, ImageDraw
import ctx as X, ground_look as LK, town_mats, ground_mats as GM

# what each key shall look like (DESIGN section 12 and section 3); None = no colour given there, the name decides
TARGET = {'g_field': '3F4430', 'g_dirt': '4C4032', 'g_mud': '453B30', 'g_yard': '565149', 'g_fan': '565149', 'g_sett': '565149', 'g_asph': '565656', 'g_slab': '8E8C86', 'g_base': '7C7A74',
    'g_ballast': '2F2A27', 'g_plough': '4C4032', 'g_salt': 'D8D6CE', 'g_line': 'BDBDB6', 'g_kerb': '7D7A72', 'g_plank': '6E655A', 'g_mason': 'A8A294',
    'field': '3F4430', 'meadow': '3F4430', 'far': '3F4430', 'crown': '8A4B22', 'hedge': '4A4530', 'spruce': '28301F', 'stubble': '7A6A48', 'furrow': '4C4032', 'dirt': '4C4032', 'earth': '4C4032', 'heap': '4C4032',
    'cobble': '565149', 'sett': '565149', 'asphalt': '565656', 'soot': '2A2826', 'slab': '8E8C86', 'ballast': '2F2A27', 'debris': '6A625A', 'salt': 'E4E2DA', 'saltw': 'E4E2DA', 'gully': 'A4ABAD',
    'plaster': 'DDD6C8', 'plaster_b': 'C2BAA8', 'w_white': 'DDD6C8', 'w_cream': 'D9CDAE', 'w_warm': 'CFC6B4', 'w_tan': 'BFB196', 'w_green': 'B9BFA0', 'w_ochre': 'B8935A',
    'e_render': 'C2BAA8', 'e_grey': 'B4B0A6', 'e_pale': 'C2BAA8', 'e_olive': '9A9D82', 'e_blue': '8E9AA2', 'brick': '84493A', 'brick_r': '84493A', 'brick_w': 'B9B4AA',
    'rubble': 'A8A294', 'ashlar': 'A8A294', 'stone': 'A8A294', 'plinth': '7F7A70', 'cellar': '8A8478', 'panel': 'B4B0A6', 'slabs': 'B4B0A6', 'siding': 'A9A79C', 'concrete': 'B4B0A6', 'sill': 'A8A294',
    'inside': 'C8C2B2', 'inside_g': '9BA096', 'tile': '7E4435', 'r_red': '7E4435', 'r_brown': '6A4034', 'r_slate': '54575B', 'r_scale': '54575B', 'r_eternit': '8D8D88', 'r_felt': '4A4A48', 'r_tin': '8C8F90',
    'roof_flat': '6E6D69', 'corrugated': '8C8F90', 'shutter_m': '8C8F90', 'gutter': '7D8080', 'iron': '4A3A30', 'timber': '3A2C24', 'timber_r': '6B2E24', 'fascia': '4A3A2E', 'barge': '5A4838', 'frame_d': '3A2C24',
    'planks': '7A6A58', 'planks_d': '54463A', 'boards': '6E5E4E', 'cover': '7A6A58', 'floor_w': '7A6350', 'floor_in': '8A6A4E', 'bark': '5A4E42', 'log': '5E5346', 'sh_green': '46604E', 'sh_red': '6B2E24', 'sh_brown': '5A4230',
    'sh_blue': '4E6A7C', 'straw': 'A8915E', 'sack': '9A8C70', 'canvas': '5C6248', 'red': 'A03A2C', 'yellow': 'D8B030', 'white': 'E2E0D8', 'frame': 'DAD8D0', 'paint': 'BDBDB6'}


def lin(a): a = np.asarray(a, float); return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def srgb(a): a = np.clip(a, 0, 1); return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
def lab(c): q = lin(c) @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / np.array([.95047, 1, 1.08883]); f = np.where(q > .008856, np.cbrt(q), 7.787 * q + 16 / 116); return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])
def rgb(h): return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
def dist(a, b): return float(np.linalg.norm(lab(a) - lab(b)))


def layers(path, own=None):
    """[(colour picture as linear array, scale)] of the colour layers with the material's own tint, contrast left out"""
    if own and os.path.exists(own + '/' + path):
        t = open(own + '/' + path, encoding='utf8').read(); q = dict(re.findall(r'"?(\w+)"?\s+"([^"]*)"', t)); out = []
        for k in ('TextureColor1', 'TextureColor2', 'TextureColor3', 'TextureColor'):
            if k in q: n = k[-1] if k[-1].isdigit() else ''; s = q.get('g_vTexCoordScale' + n, '[1 1]'); out.append((lin(np.asarray(Image.open(own + '/' + q[k]).convert('RGB').resize((1024, 1024), Image.BOX), float) / 255), float(s.strip('[]').split()[0])))
        return out
    sh, P = GM.params(path); out = []
    for k, v in GM.colours(P):
        n = k[-1] if k[-1].isdigit() else ''; a = lin(np.asarray(GM.image(v, 1024)[0].convert('RGB'), float) / 255); t = np.array(P.get('g_vTextureColorTint' + n) or P.get('g_vLayer1Tint') or (1, 1, 1), float)[:3]
        out.append((a * t * float(P.get('g_fTextureColorBrightness' + n, 1.0)), float((P.get('g_vTexCoordScale' + (n or '')) or (1, 1))[0])))
    return out


def tint(key):
    """the vertex tint of the ground classes that use this key: the first one stands for all"""
    return next((np.array(c[1]) for c in LK.CLS.values() if c[0] == key), np.ones(3))


def swatch(a, units, span, px, scale=1.0):
    """span x span units of the picture at px pixels, with a proper reduction"""
    h, w = a.shape[:2]; ss = 4 if span < 400 else 8; u = (np.arange(px * ss) + .5) * span / (px * ss) / units * scale; x = (u % 1 * w).astype(int); y = (u * w / h % 1 * h).astype(int)
    return a[np.ix_(y, x)].reshape(px, ss, px, ss, 3).mean((1, 3))


def main():
    a = [q for q in sys.argv[1:] if not q.startswith('--')]; out = a[0]; X.MATS.update(LK.MATS_G); own = None; os.makedirs(out, exist_ok=True)
    if '--own' in sys.argv: import ground_own as GO; own = GO.OUT; GO.use(None)
    keys = a[1:] or list(X.MATS); res = {}; cells = []
    for k in keys:
        p, u, _ = X.MATS[k]; L = layers(p, own)
        for i, (q, s) in enumerate(L):
            v = lin(tint(k)) if k.startswith('g_') else 1.0; m = srgb((q * v).reshape(-1, 3).mean(0)); T = TARGET.get(k); d = dist(m, rgb(T)) if T else None
            res[k + ('' if i == 0 else '/%d' % (i + 1))] = dict(path=p, units=u, mean='%02X%02X%02X' % tuple(int(round(c * 255)) for c in m), target=T, lab=None if d is None else round(d, 1))
            cells.append((k + ('' if len(L) == 1 else ' layer %d' % (i + 1)), p, u / s, q * v, m, T, d))
    n = 20
    for name, span in (('sheet', 128), ('far', 1600)):
        for j in range(0, len(cells), n):
            S = Image.new('RGB', (5 * 270, 4 * 300), (30, 30, 30)); d = ImageDraw.Draw(S)
            for i, (k, p, u, q, m, T, e) in enumerate(cells[j:j + n]):
                x, y = i % 5 * 270, i // 5 * 300; S.paste(Image.fromarray((srgb(swatch(q, u, span, 256)) * 255).astype(np.uint8)), (x, y)); d.rectangle((x, y + 256, x + 128, y + 270), tuple(int(c * 255) for c in m))
                if T: d.rectangle((x + 128, y + 256, x + 255, y + 270), tuple(int(c * 255) for c in rgb(T)))
                if span == 128: [d.line((x + 256, y + g * 16, x + (266 if g % 2 else 262), y + g * 16), (255, 255, 0)) for g in range(16)]; d.line((x + 268, y + 112, x + 268, y + 256), (255, 0, 0), 2)
                d.text((x + 2, y + 271), '%s  %g u' % (k, u), fill=(255, 255, 0)); d.text((x + 2, y + 284), '%s %s' % (p.split('/')[-1][:-5][-34:], '' if e is None else 'dE %.0f' % e), fill=(255, 255, 255))
            S.save('%s/%s_%d.jpg' % (out, name, j // n), quality=90)
    json.dump(res, open(out + '/colour.json', 'w'), indent=1); bad = [(k, v['mean'], v['target'], v['lab']) for k, v in res.items() if v['lab'] and v['lab'] > 6]
    print(len(res), 'pictures;', len(bad), 'over 6 Lab steps'); [print('  %-14s %s -> %s  %.0f' % q) for q in sorted(bad, key=lambda q: -q[3])]


if __name__ == '__main__': main()
