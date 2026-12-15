"""Turn the Blender renders into Doom weapon frames, in tools/zviews.py's output format, and draw the review sheets.

python post.py [--renders renders] [--out out] [--sheet sheet.png] [--only ZIMP]
- downscale the 4:3 render to the 320x200 Doom screen (Lanczos on premultiplied RGBA, so 1 Doom pixel = 1 output
  pixel, tall like Doom's), light unsharp mask (the crisp digitised look of the Freedoom weapons)
- hard alpha (coverage >= 0.5), the side columns (x < 3, x >= 317) and, for full-view frames, zviews' oval kept clear
- map to PLAYPAL: perceptual (CIELAB) nearest colour among the indices the creature's own sprites use, with damped
  serpentine Floyd-Steinberg error diffusion plus a little seeded noise, which gives the noisy grain of the
  digitised originals rather than an ordered pattern
- crop, write <out>/<name>.png (lower case, RGBA, palette colours, alpha 0/255) and offsets.json {NAME0: [left, top]}
  with left = 1 - x0, top = 16 - y0 like zviews.crop()
"""
import json, os, sys, glob
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, TOOLS)
import assets
import zviews as ZV

VW, VH = 320, 200
PAL = assets.PAL.astype(np.float64)
FD = assets.FD
ORDER = ['ZIMPA', 'ZIMPB', 'ZIMPC', 'ZIMPD', 'ZIMFA', 'ZIMFB', 'ZIMFC',
         'ZDMNA', 'ZDMNB', 'ZDMNC', 'ZDMND', 'ZSKLA', 'ZSKLB', 'ZSKLC']
OVAL_FRAMES = {'ZDMNA', 'ZDMNB', 'ZDMNC', 'ZDMND', 'ZSKLA', 'ZSKLB', 'ZSKLC'}

# per creature: which sprites supply the palette, plus tone controls applied before quantising
CFG = {
    'ZIMP': dict(sprites=['troo'], gain=1.0, gamma=1.0, sat=1.3),
    'ZIMF': dict(sprites=['troo', 'bal1'], gain=1.0, gamma=1.0, sat=1.3),
    'ZDMN': dict(sprites=['sarg'], gain=1.0, gamma=1.0, sat=1.3),
    'ZSKL': dict(sprites=['skul', 'fire'], gain=1.0, gamma=1.0, sat=1.0),
}
DIFFUSE = 0.6      # error diffusion strength
NOISE = 2.2        # +- Lab units of seeded noise before quantising


def srgb_to_lab(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


_palcache = {}


def creature_indices(prefixes):
    key = tuple(prefixes)
    if key in _palcache:
        return _palcache[key]
    lut = {tuple(c): i for i, c in reversed(list(enumerate(assets.PAL)))}
    used = set()
    for p in prefixes:
        for f in glob.glob(os.path.join(FD, 'sprites', p + '*.png')):
            a = assets.load_rgba(f)
            m = a[..., 3] > 0
            for c in np.unique(a[m, :3].reshape(-1, 3), axis=0):
                i = lut.get(tuple(c))
                if i is not None:
                    used.add(i)
    idx = np.array(sorted(used))
    _palcache[key] = idx
    return idx


def load_render(path):
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im).astype(np.float32) / 255.0
    pm = a.copy(); pm[..., :3] *= a[..., 3:4]
    chans = [Image.fromarray(pm[..., k]).resize((VW, VH), Image.LANCZOS) for k in range(4)]
    s = np.clip(np.stack([np.asarray(c) for c in chans], -1), 0, 1)
    al = s[..., 3]
    rgb = np.where(al[..., None] > 1e-4, s[..., :3] / np.maximum(al[..., None], 1e-4), 0)
    return np.clip(rgb, 0, 1), al


def quantise(rgb, mask, idx, seed):
    pal_lab = srgb_to_lab(PAL[idx])
    lab = srgb_to_lab(rgb * 255.0)
    rng = np.random.RandomState(seed)
    lab = lab + rng.uniform(-NOISE, NOISE, lab.shape) * np.array([1, 0.5, 0.5])
    out = np.full((VH, VW), -1, np.int32)
    err = np.zeros_like(lab)
    for y in range(VH):
        xs = range(VW) if y % 2 == 0 else range(VW - 1, -1, -1)
        dx = 1 if y % 2 == 0 else -1
        for x in xs:
            if not mask[y, x]:
                continue
            want = lab[y, x] + err[y, x]
            d = ((pal_lab - want) ** 2 * np.array([1.0, 1.4, 1.4])).sum(1)
            k = int(np.argmin(d))
            out[y, x] = idx[k]
            e = (want - pal_lab[k]) * DIFFUSE
            e = np.clip(e, -18, 18)
            for (ox, oy, w) in ((dx, 0, 7), (-dx, 1, 3), (0, 1, 5), (dx, 1, 1)):
                xx, yy = x + ox, y + oy
                if 0 <= xx < VW and yy < VH and mask[yy, xx]:
                    err[yy, xx] += e * (w / 16.0)
    return out


def process(name, renders):
    sp = name[:4]
    cfg = CFG[sp]
    rgb, al = load_render(os.path.join(renders, name + '.png'))
    mask = al >= 0.5
    mask[:, :3] = False; mask[:, VW - 3:] = False
    if name in OVAL_FRAMES:
        mask &= ZV.OVAL < 1
    # tone
    rgb = np.clip(rgb * cfg['gain'], 0, 1) ** cfg['gamma']
    if cfg['sat'] != 1.0:
        g = rgb.mean(-1, keepdims=True)
        rgb = np.clip(g + (rgb - g) * cfg['sat'], 0, 1)
    im = Image.fromarray((rgb * 255).astype(np.uint8)).filter(ImageFilter.UnsharpMask(radius=1.0, percent=55, threshold=1))
    rgb8 = np.asarray(im).astype(np.float64)
    idx = creature_indices(cfg['sprites'])
    q = quantise(rgb8 / 255.0, mask, idx, seed=hash(name) & 0xffff if False else sum(map(ord, name)))
    img = np.zeros((VH, VW, 4), np.uint8)
    m = q >= 0
    img[m, :3] = assets.PAL[q[m]]
    img[m, 3] = 255
    return img


def main():
    a = sys.argv
    arg = lambda k, d: a[a.index(k) + 1] if k in a else d
    renders = os.path.join(HERE, arg('--renders', 'renders'))
    out = os.path.join(HERE, arg('--out', 'out'))
    sheet = os.path.join(HERE, arg('--sheet', 'sheet.png'))
    only = arg('--only', None)
    os.makedirs(out, exist_ok=True)
    full = {}
    offs_path = os.path.join(out, 'offsets.json')
    offs = json.load(open(offs_path)) if os.path.exists(offs_path) else {}
    for n in ORDER:
        if only and not n.startswith(only):
            if os.path.exists(os.path.join(out, n.lower() + '0.png')) and n + '0' in offs:      # reuse for the sheet
                c = np.asarray(Image.open(os.path.join(out, n.lower() + '0.png')).convert('RGBA'))
                lo, to = offs[n + '0']; x0, y0 = 1 - lo, 16 - to
                img = np.zeros((VH, VW, 4), np.uint8); img[y0:y0 + c.shape[0], x0:x0 + c.shape[1]] = c
                full[n] = img
            continue
        if not os.path.exists(os.path.join(renders, n + '.png')):
            continue
        img = process(n, renders)
        full[n] = img
        c, o, (x0, y0) = ZV.crop(img)
        Image.fromarray(c).save(os.path.join(out, n.lower() + '0.png'))
        offs[n + '0'] = list(o)
        print('%s0 %3dx%-3d at %3d,%3d offsets %s' % (n, c.shape[1], c.shape[0], x0, y0, o))
        if n.endswith('A') and y0 < ZV.IDLE_TOP:
            print('  WARNING: idle frame reaches y %d (limit %d)' % (y0, ZV.IDLE_TOP))
        side = int(img[:180, :2, 3].astype(bool).sum() + img[:180, -2:, 3].astype(bool).sum())
        if side:
            print('  WARNING: %d side pixels' % side)
    offs = {k: offs[k] for k in [n + '0' for n in ORDER] if k in offs}
    json.dump(offs, open(offs_path, 'w'), indent=1)
    make_sheet(full, sheet)


def make_sheet(full, path):
    bg = ZV.doom_bg()
    refs = [('PUNGA0', ZV.ref_frame('PUNGA0')), ('PISGA0', ZV.ref_frame('PISGA0')), ('SHTGA0', ZV.ref_frame('SHTGA0'))]
    cells = refs + [(n + '0', full[n]) for n in ORDER if n in full]
    gap = 8
    cw = VW + gap + VW * 3
    ch = VH * 3 + 22
    cols = 3
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (cw + gap * 2), rows * (ch + gap)), (20, 20, 24))
    dr = ImageDraw.Draw(sheet)
    for i, (n, img) in enumerate(cells):
        x, y = (i % cols) * (cw + gap * 2), (i // cols) * (ch + gap)
        one = Image.fromarray(ZV.composite(bg, img))
        sheet.paste(one, (x, y + 22))
        sheet.paste(one.resize((VW * 3, VH * 3), Image.NEAREST), (x + VW + gap, y + 22))
        dr.text((x + 4, y + 5), n + ('  Freedoom reference' if i < 3 else '  1x / 3x'), fill=(255, 255, 0))
    sheet.save(path)
    print('sheet', path, sheet.size)
    # 1920x1080 mocks with the status bar (zviews' own mock) for the four idle/hero frames
    if all(k in full for k in ('ZIMPA', 'ZIMFB', 'ZDMNA', 'ZSKLA')):
        ZV.mock_ingame(full, os.path.join(os.path.dirname(path), 'sheet_ingame.png'))
    # per-creature 3x strips for close review
    for sp in ('ZIMP', 'ZIMF', 'ZDMN', 'ZSKL'):
        names = [n for n in ORDER if n.startswith(sp) and n in full]
        if not names:
            continue
        ref = {'ZIMP': 'PUNGA0', 'ZIMF': 'PISGA0', 'ZDMN': 'SHTGA0', 'ZSKL': 'PUNGB0'}[sp]
        ims = [Image.fromarray(ZV.composite(bg, ZV.ref_frame(ref)))] + [Image.fromarray(ZV.composite(bg, full[n])) for n in names]
        s = Image.new('RGB', (len(ims) * (VW * 2 + 6), VH * 2), (20, 20, 24))
        for k, im in enumerate(ims):
            s.paste(im.resize((VW * 2, VH * 2), Image.NEAREST), (k * (VW * 2 + 6), 0))
        s.save(os.path.join(os.path.dirname(path), 'strip_%s.png' % sp))


if __name__ == '__main__':
    main()
