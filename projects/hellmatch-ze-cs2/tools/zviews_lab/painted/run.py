"""Render the painted zombie view frames.

usage: python run.py [--S 6] [--jobs 7] [--only ZIMPA,ZDMN] [--out out] [--sheet sheet.png] [--fast]
writes out/<spr><f>0.png (RGBA, 1 px = 1 Doom pixel, palette colours only, alpha 0/255) and out/offsets.json
{NAME: [left, top]} in zviews.py's convention (screen x = 1 - left, screen y = 16 - top), plus hi/<name>.png (the
unquantised render at 2x) and the review sheet + in-game mock.
"""
import os, sys, json, time, argparse, zlib
from multiprocessing import Pool
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import frames as FR  # noqa: E402

IDLE_TOP = 122
DITHER = 0.62          # damped Floyd-Steinberg: the soft grain of a digitised photo, not a pattern
def _no_pure_reds(ix):
    """the flesh worm: keep Doom's pink-to-maroon flesh ramp (16-47) but drop the saturated pure reds (174-189):
    dithered against the flesh ramp they make a red/pink checker"""
    P = (E.PAL[ix] * 255).astype(int)
    return [i for i, p in zip(ix, P) if not (p[0] > 90 and (p[1] < 10 or (p[0] == 255 and p[1] == 63)))]


# (body sprites, drop the pure-red ramps from the body set, fire sprites): flesh and fire are quantised separately so
# error diffusion never sprinkles fire reds into dark brown hide (the digitised originals have no such speckle)
PALSETS = {
    'ZIMP': (['TROO', 'PUNG'], True, ['BAL1', 'FIRE']),
    'ZIMF': (['TROO', 'PUNG'], True, ['BAL1', 'FIRE']),
    'ZDMN': (['SARG', 'PUNG', 'POL5'], _no_pure_reds, ['BAL1']),
    'ZSKL': (['SKUL', 'SARG'], False, ['FIRE', 'BAL1']),
}
_Q = {}


def _no_reds(ix):
    P = (E.PAL[ix] * 255).astype(int)
    return [i for i, p in zip(ix, P) if not (p[0] > 1.7 * max(p[1], 1) and abs(p[1] - p[2]) < 14 and p[0] > 50)]


def quantiser(spr, fire=False):
    key = (spr, fire)
    if key not in _Q:
        body, nored, fs = PALSETS[spr]
        if fire:
            ix = E.sprite_indices(fs)
        else:
            ix = E.sprite_indices(body)
            if callable(nored):
                ix = nored(ix)
            elif nored:
                ix = _no_reds(ix)
        _Q[key] = E.Quantiser(ix)
    return _Q[key]


def render(job):
    name, S, out = job
    t0 = time.time()
    spr, f = name[:4], name[4]
    cv = E.Canvas(S)
    cv.idle = False; cv.oval = False
    FR.FRAMES[spr][1](cv, f)
    col, cov = E.shade(cv, **getattr(cv, 'shade_kw', {}))
    rgb, alpha = E.downscale(col, cov, S)
    # view-panel rules: keep off the left/right 3 columns; full-view frames stay inside the oval; idle frames low
    yy, xx = np.mgrid[0:E.VH, 0:E.VW]
    keep = (xx >= 3) & (xx < E.VW - 3)
    if cv.oval:
        keep &= np.hypot((xx + 0.5 - 160) / 157.0, (yy + 0.5 - 100) / 175.0) < 1
    if cv.idle:
        keep &= yy >= IDLE_TOP
    alpha &= keep
    # drop stray specks (single pixels and pairs with fewer than 2 opaque neighbours): Doom sprites have none
    for _ in range(2):
        p = np.pad(alpha, 1)
        nb = sum(p[1 + dy:1 + dy + E.VH, 1 + dx:1 + dx + E.VW] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                 if dy or dx)
        alpha = alpha & (nb >= 2)
    S = cv.S
    em = cv.emit.reshape(E.VH, S, E.VW, S).mean((1, 3)) > 0.5
    sd = zlib.crc32(name.encode()) % 1000
    ind = quantiser(spr)(rgb, alpha & ~em, strength=DITHER, grain=0.008, seed=sd)
    if (alpha & em).any():
        indf = quantiser(spr, True)(rgb, alpha & em, strength=DITHER, grain=0.008, seed=sd + 1)
        ind = np.where(alpha & em, indf, ind)
    img = E.to_rgba(ind)
    os.makedirs(os.path.join(out, 'hi'), exist_ok=True)
    hi = (np.clip(col, 0, 1) * 255).astype(np.uint8)
    a = (cov * 255).astype(np.uint8)
    Image.fromarray(np.dstack([hi, a])).resize((E.VW * 3, E.VH * 3), Image.LANCZOS).save(
        os.path.join(out, 'hi', name.lower() + '.png'))
    Image.fromarray(img).save(os.path.join(out, 'hi', name.lower() + '_full.png'))
    print('%s done in %.1fs' % (name, time.time() - t0), flush=True)
    return name, img


def crop(img):
    ys, xs = np.nonzero(img[..., 3])
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    return img[y0:y1, x0:x1], [int(1 - x0), int(16 - y0)], (x0, y0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--S', type=int, default=6)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--only', default='')
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    ap.add_argument('--sheet', default=os.path.join(HERE, 'sheet.png'))
    a = ap.parse_args()
    names = [s + f for s, (fs, _) in FR.FRAMES.items() for f in fs]
    if a.only:
        names = [n for n in names if any(n.startswith(o) for o in a.only.split(','))]
    os.makedirs(a.out, exist_ok=True)
    jobs = [(n, a.S, a.out) for n in names]
    t0 = time.time()
    if a.jobs > 1 and len(jobs) > 1:
        with Pool(min(a.jobs, len(jobs))) as p:
            res = p.map(render, jobs, chunksize=1)
    else:
        res = [render(j) for j in jobs]
    full = dict(res)
    offp = os.path.join(a.out, 'offsets.json')
    offs = json.load(open(offp)) if os.path.exists(offp) else {}
    for n, img in full.items():
        c, o, (x0, y0) = crop(img)
        Image.fromarray(c).save(os.path.join(a.out, n.lower() + '0.png'))
        offs[n + '0'] = o
        cover = (img[..., 3] > 0).mean() * 100
        print('%s0 %3dx%-3d at %3d,%3d offsets %s cover %4.1f%%' % (n, c.shape[1], c.shape[0], x0, y0, o, cover))
        if n[4] == 'A' and y0 < IDLE_TOP:
            print('  WARNING: idle frame reaches y %d' % y0)
        side = int(img[:180, :2, 3].astype(bool).sum() + img[:180, -2:, 3].astype(bool).sum())
        if side:
            print('  WARNING: %d side-edge pixels' % side)
    order = [s + f + '0' for s, (fs, _) in FR.FRAMES.items() for f in fs]
    offs = {k: offs[k] for k in order if k in offs}
    json.dump(offs, open(offp, 'w'), indent=1)
    print('total %.1fs' % (time.time() - t0))
    import sheet
    sheet.make(a.out, a.sheet)


if __name__ == '__main__':
    main()
