"""ground_mats.py: what a stock ground material is made of: shader, layers, texture paths, tiling numbers, and a contact sheet of its layers. Reads the install's pak only.

  python test/gen/ground_mats.py out.jpg materials/.../a.vmat materials/.../b.vmat [--all]
info(path) -> dict(shader, params, colour=[(path, mean sRGB)], ...) and image(path, size) are used by ground_view.py too. AI-generated (Claude) for skink52."""
import os, re, sys
sys.dont_write_bytecode = True
ROOT = os.path.abspath(__file__)
for _ in range(5): ROOT = os.path.dirname(ROOT)
sys.path[:0] = [ROOT + '/create', ROOT + '/tools', ROOT + '/create/s2']
import numpy as np
from PIL import Image, ImageDraw
import vtexread as V, vmatc


def params(path):
    kv = vmatc.parse(V.vpk_read(path + '_c')); P = {}
    for k, f in (('m_intParams', 'm_nValue'), ('m_floatParams', 'm_flValue'), ('m_vectorParams', 'm_value'), ('m_textureParams', 'm_pValue')):
        for p in kv.get(k) or []: P[p['m_name']] = p[f]
    return kv['m_shaderName'], P


def image(tex, size=512):
    """RGB(A) picture of a compiled texture, scaled down to size"""
    d = V.vpk_read(tex if tex.endswith('_c') else tex + '_c')
    im = V.decode_vtex(d, 0); im = im if isinstance(im, Image.Image) else Image.fromarray(im); r = size / max(im.size)
    return im.resize((max(1, round(im.size[0] * r)), max(1, round(im.size[1] * r))), Image.BOX if r < 1 else Image.NEAREST), im.size


def colours(P):
    """texture params that hold a colour picture, in layer order"""
    return [(k, v) for k, v in sorted(P.items()) if isinstance(v, str) and re.search(r'^g_t(Color[123A-C]?|BaseColor|Albedo|Layer.Color|ColorA|ColorB)$', k)]


if __name__ == '__main__':
    out, mats = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith('--')]; full = '--all' in sys.argv; rows = []
    for m in mats:
        try: sh, P = params(m)
        except Exception as e: print('--', m, type(e).__name__, e); continue
        print('##', m, sh); row = []
        for k, v in sorted(P.items()):
            if full or re.search(r'Scale|Tint|LAYER|WET|TexCoord|Rotation|^g_tColor|Contrast|Softness', k): print('   ', k, v if not isinstance(v, (list, tuple)) else [round(float(x), 3) for x in v])
        for k, v in colours(P):
            try: im, sz = image(v, 256); a = np.asarray(im.convert('RGB'), float); row.append((k, v, im.convert('RGB'), sz, a.reshape(-1, 3).mean(0).round().astype(int)))
            except Exception as e: print('    !', k, v, type(e).__name__, e)
        rows.append((m, row))
    W = 270 * max(1, max(len(r) for _, r in rows)); sheet = Image.new('RGB', (W, 300 * len(rows)), (30, 30, 30)); d = ImageDraw.Draw(sheet)
    for j, (m, row) in enumerate(rows):
        d.text((4, 300 * j + 2), '/'.join(m.split('/')[-2:]), fill=(255, 255, 0))
        for i, (k, v, im, sz, c) in enumerate(row): sheet.paste(im.resize((262, 262)), (270 * i, 300 * j + 16)); d.text((270 * i + 2, 300 * j + 280), '%s %s %s' % (k[3:], sz, list(c)),
                fill=(255, 255, 255))
    sheet.save(out, quality=85)
