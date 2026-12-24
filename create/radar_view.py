"""How the minimap shows a radar picture: draws it at the size CS2 uses, one texture tap per screen pixel, turned as in play, and measures how
much it crawls. For whoever makes a radar picture (tools/make_radar.py, create/loading.py, by hand): see before the compile that a picture is too fine.

usage: python radar_view.py <radar.png> [<other.png> ...] [--units 12800 | --overview resource/overviews/<map>.txt] [--screen 1080] [--radar-scale 0.7]
                            [--at 0.5,0.5 ...] [--turn 0,20,40] [--out sheet.png] [--json out.json]
       python radar_view.py --selftest
  several pictures   one column each: before / after, or 1024 against 2048     --at   middles of the views, 0..1 of the picture, or world x,y with --overview
  --units            world units the whole picture spans (--overview reads it: "scale" x the picture's pixels)

What CS2 does (read from client.dll of 23 Dec 2026; not compared with a screenshot): the whole picture is drawn 2.4 x the radar panel wide x
cl_radar_scale, whatever its size in pixels. The panel is 290 px at 1080p, so at scale 0.7 the whole map is 487 screen pixels wide. A UI picture has one mip:
each screen pixel takes one bilinear sample, so whatever is finer than a screen pixel comes and goes while the player moves and turns.
Printed: world units per screen pixel (nothing that matters should be under 2-3 pixels of that), picture pixels per screen pixel, and
  crawl    mean change (of 255) between the view moved by half a screen pixel and what it should be, the mean of its neighbours. For comparing pictures
           of one map: lower is calmer. On one 12,800-u map: 10.9 with fine grain, 7.5 without, 14.2 for the calm one at 2048 px (1080p, scale 0.7)
The view is square; the game's radar may be round and draws players and names over it.

How far checked: Unit tested; the figures above are Simulated. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

PANEL, WIDE = 290.0, 2.4        # radar panel px at 1080p; picture width in panels at cl_radar_scale 1


def drawn_width(screen=1080, radar_scale=0.7): return WIDE * PANEL * screen / 1080.0 * radar_scale


def view(img, width, centre=(0.5, 0.5), panel=290, turn=0.0):
    """what the minimap shows: the picture drawn `width` screen px wide, a panel x panel window round `centre` (0..1), turned by `turn` degrees"""
    a = np.asarray(img.convert('RGB') if isinstance(img, Image.Image) else img, np.float32); h, w = a.shape[:2]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn)); g = np.arange(panel) - (panel - 1) / 2.0; gx, gy = np.meshgrid(g, g)
    x = centre[0] * w + (gx * c - gy * s) * w / width - 0.5; y = centre[1] * h + (gx * s + gy * c) * h / width - 0.5
    return np.stack([ndimage.map_coordinates(a[..., i], [y, x], order=1, mode='constant') for i in range(3)], -1)


def crawl(img, width, centre=(0.5, 0.5), panel=290):
    v0 = view(img, width, centre, panel); v1 = view(img, width, (centre[0] + 0.5 / width, centre[1] + 0.5 / width), panel)
    return float(np.abs(v1[:-1, :-1] - (v0[:-1, :-1] + v0[1:, 1:] + v0[1:, :-1] + v0[:-1, 1:]) / 4).mean())


def overview(path):
    """(pos_x, pos_y, scale) of an overview text"""
    t = open(path, encoding='utf-8', errors='replace').read(); v = [re.search(r'"?%s"?\s+"?(-?[\d.]+)' % k, t) for k in ('pos_x', 'pos_y', 'scale')]
    if not all(v): raise ValueError('%s: pos_x, pos_y and scale are needed' % path)
    return tuple(float(m.group(1)) for m in v)


def sheet(imgs, names, spots, turns, width, panel, path):
    W = Image.new('RGB', (len(imgs) * (panel + 10) + 10, len(spots) * (panel + 28) + 8), (24, 24, 24)); d = ImageDraw.Draw(W)
    for j, (nm, c) in enumerate(spots):
        for i, im in enumerate(imgs):
            W.paste(Image.fromarray(view(im, width, c, panel, turns[j % len(turns)]).clip(0, 255).astype(np.uint8)), (10 + i * (panel + 10), 24 + j * (panel + 28)))
            d.text((12 + i * (panel + 10), 8 + j * (panel + 28)), '%s  %s  turned %g' % (names[i], nm, turns[j % len(turns)]), fill=(255, 255, 255))
    W.save(path)


def selftest():
    bad = 0
    def check(name, ok):
        nonlocal bad
        print('%-4s %s' % ('ok' if ok else 'FAIL', name)); bad += not ok
    check('487 px at 1080p and scale 0.7, 974 at 4K', round(drawn_width()) == 487 and round(drawn_width(2160)) == 974)
    y, x = np.mgrid[0:1024, 0:1024]; flat = np.full((1024, 1024, 3), 90, np.uint8); fine = flat.copy(); fine[((x // 2 + y // 2) % 2).astype(bool)] = 160; broad = flat.copy(); broad[((x // 64 + y // 64) % 2).astype(bool)] = 160
    w = drawn_width(); c = [crawl(q, w) for q in (flat, broad, fine)]; print('    crawl flat %.2f, 64-px squares %.2f, 2-px squares %.2f' % tuple(c)); check('one colour is still, fine grain crawls more than broad shapes', c[0] < 1e-3 and c[2] > 3 * c[1] > 0)
    dot = np.zeros((1000, 1000, 3), np.uint8); dot[195:206, 295:306] = 255; v = view(dot, 1000.0, (0.3, 0.2), 101)[..., 0]; q = np.argwhere(v > 128).mean(0); check('a place stands in the middle of its view, also turned', np.allclose(q, 50, atol=1.0) and np.allclose(np.argwhere(view(dot, 1000.0, (0.3, 0.2), 101, 33.0)[..., 0] > 128).mean(0), 50, atol=1.0))
    one = view(dot, 500.0, (0.5, 0.5), 501)[..., 0]; check('drawn at half size it is half as large', 20 <= (one > 128).sum() <= 40)
    far = np.zeros((1000, 1000, 3), np.uint8); far[495:506, 295:306, 0] = 255; far[495:506, 695:706, 1] = 255; far[295:306, 495:506, 2] = 255; at = [np.argwhere(view(far, 500.0, (0.5, 0.5), 501)[..., i] > 128).mean(0) for i in range(3)]
    check('and distances are halved, across and down', np.allclose(at, [(250, 150), (250, 350), (150, 250)], atol=1.0))
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'm.txt'); open(p, 'w').write('"m"\n{\n "material" "overviews/m"\n "pos_x" "-6400"\n "pos_y" "6400"\n "scale" "12.5"\n}\n'); check('overview text', overview(p) == (-6400.0, 6400.0, 12.5))
        g = os.path.join(d, 'a.png'); Image.fromarray(fine).save(g); s = os.path.join(d, 's.png'); check('command line and sheet', main([g, g, '--overview', p, '--at', '0,0', '--at', '-3000,2000', '--out', s]) == 0 and Image.open(s).size == (610, 644))
    print('%d failed' % bad); return 1 if bad else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if '--selftest' in argv: return selftest()
    argv = [' ' + v if re.match(r'-[\d.]', v) else v for v in argv]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('pictures', nargs='+'); ap.add_argument('--units', type=float); ap.add_argument('--overview')
    ap.add_argument('--screen', type=float, default=1080.0); ap.add_argument('--radar-scale', type=float, default=0.7); ap.add_argument('--at', action='append'); ap.add_argument('--turn', default='0,20,40'); ap.add_argument('--out'); ap.add_argument('--json')
    a = ap.parse_args(argv)
    try: ims = [Image.open(p).convert('RGB') for p in a.pictures]; ov = overview(a.overview) if a.overview else None
    except (OSError, ValueError) as e: print('cannot read: %s' % e, file=sys.stderr); return 2
    units = a.units or (ov[2] * ims[0].width if ov else None); w = drawn_width(a.screen, a.radar_scale); panel = int(round(PANEL * a.screen / 1080.0)); spots = []
    for q in a.at or (['0.5,0.5'] if not ov else [None]):
        if q is None: spots.append(('middle', (0.5, 0.5))); continue
        x, y = (float(v) for v in q.split(',')); spots.append((q.strip(), ((x - ov[0]) / units, (ov[1] - y) / units) if ov else (x, y)))
    print('drawn %.0f screen px wide at %gp, cl_radar_scale %g%s' % (w, a.screen, a.radar_scale, ': %.1f u per screen pixel, so keep what matters over %.0f u' % (units / w, 3 * units / w) if units else ''))
    names = [os.path.basename(p) for p in a.pictures]; rows = []
    for n, im in zip(names, ims):
        c = [crawl(im, w, s[1], panel) for s in spots]; rows.append(dict(picture=n, px=im.width, px_per_screen_px=round(im.width / w, 2), crawl=[round(v, 2) for v in c])); print('  %-32s %d px, %.1f picture px per screen px, crawl %s' % (n, im.width, im.width / w, ' '.join('%.1f' % v for v in c)))
    if a.out: sheet(ims, names, spots, [float(v) for v in a.turn.split(',')], w, panel, a.out); print('  ' + a.out)
    if a.json:
        with open(a.json, 'w') as f: json.dump(dict(width=round(w, 1), units_per_px=units and round(units / w, 2), pictures=rows), f, indent=1)
    return 0


if __name__ == '__main__': sys.exit(main())
