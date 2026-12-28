"""class_portraits.py: the men on the class cards of the briefing room, cut out of pictures taken in CS2.

  python tools/class_portraits.py <shots folder> [<shots folder> ...] [--out folder]

The pictures come from a hidden CS2 with lab/debug/95_pair.js: `cfp pose <own|foe> <class> x y yaw [pistol]` stands one man before the camera, `cfp pose none` takes him away:
u_<w|e>_<class>.jpg (and _b, the same a moment later) and u_none.jpg from the very same camera. What differs from the empty picture is the man; a later folder wins.
Out: <w|e>_<inf|snp|sup|med>.png, 248 x 256, for tools/cf_hud.py (COLDFRONT_PORTRAITS). The soldiers are private: neither the pictures nor the cut-outs go into a repo. AI-generated (Claude) for skink52."""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd
KEYS = {'rifleman': 'inf', 'sniper': 'snp', 'support': 'sup', 'medic': 'med'}
W, H = 248, 256


def pic(p): return np.asarray(Image.open(p).convert('RGB')).astype('f4')


def cut(man, none):
    """alpha of the man: difference from the empty place, holes shut, one piece, soft edge. The empty picture is first brought to the same exposure (CS2's eye adapts between the two)"""
    none = np.minimum(none * np.median(man / np.maximum(none, 8), axis=(0, 1)), 255)
    d = np.abs(nd.gaussian_filter(man, (1, 1, 0)) - nd.gaussian_filter(none, (1, 1, 0))).max(2); hard = d > 15
    hard = nd.binary_closing(hard, iterations=2); lab, n = nd.label(hard); size = nd.sum(hard, lab, range(1, n + 1)); m = lab == 1 + int(np.argmax(size))
    gaps, k = nd.label(nd.binary_fill_holes(m) & ~m); big = nd.sum(gaps > 0, gaps, range(1, k + 1)); m |= np.isin(gaps, 1 + np.nonzero(np.asarray(big) < 160)[0])      # small holes are cloth like the sky; big ones are the gap under an arm
    sky = (np.abs(nd.gaussian_filter(man, (1, 1, 0)) - nd.gaussian_filter(none, (1, 1, 0))).max(2) < 9) & m; gl, k = nd.label(nd.binary_opening(sky, iterations=2)); big = nd.sum(gl > 0, gl, range(1, k + 1)); m &= ~nd.binary_dilation(np.isin(gl, 1 + np.nonzero(np.asarray(big) > 160)[0]), iterations=2)
    m = nd.binary_erosion(nd.binary_opening(m, iterations=1), iterations=1); return np.clip(nd.gaussian_filter(m.astype('f4'), 1.2) * 1.7 - .6, 0, 1)


def portrait(man, a):
    """chest up, the helmet at a fifth of the height; a little more light and contrast than the overcast day gives"""
    ys, xs = np.nonzero(a[:, :] > .5); top = None; h = man.shape[0]
    cols = a > .5; body = cols[int(h * .75)]; bx = np.nonzero(body)[0]; cx = (bx.min() + bx.max()) / 2                              # hips: where the man stands, whatever the gun does
    band = cols[:, int(cx - 90):int(cx + 90)].sum(1); top = int(np.argmax(band > 45)); size = int(h * .40); x0 = int(cx - size * .5 * W / H); y0 = int(top - size * .17)
    x0 += int(size * .03); box = (x0, y0, x0 + int(size * W / H), y0 + size)
    g = np.clip(man / 255, 0, 1); lum = g.mean(2, keepdims=True); g = lum + (g - lum) * 1.12; g = np.clip(g, 0, 1) ** .74; g = np.clip((g - .5) * 1.16 + .54, 0, 1)
    im = Image.fromarray((np.dstack([g, a]) * 255).astype('u1'), 'RGBA').crop(box).resize((W, H), Image.LANCZOS); r, gg, b, al = im.split()
    return Image.merge('RGBA', (*Image.merge('RGB', (r, gg, b)).filter(ImageFilter.UnsharpMask(1.2, 70, 2)).split(), al))


def main(argv):
    out = argv[argv.index('--out') + 1] if '--out' in argv else os.environ.get('COLDFRONT_PORTRAITS', 'F:/CS2Offload/coldfront_work_20261228/portraits')
    dirs = [a for i, a in enumerate(argv) if a != '--out' and (i == 0 or argv[i - 1] != '--out')]; os.makedirs(out, exist_ok=True); n = 0
    for d in dirs:
        none = pic(d + '/u_none.jpg')
        for s in 'we':
            for c, k in KEYS.items():
                f = '%s/u_%s_%s.jpg' % (d, s, c)
                if os.path.exists(f): m = pic(f); portrait(m, cut(m, none)).save('%s/%s_%s.png' % (out, s, k)); n += 1
    print('portraits: %d in %s' % (n, out))


if __name__ == '__main__': main(sys.argv[1:])
