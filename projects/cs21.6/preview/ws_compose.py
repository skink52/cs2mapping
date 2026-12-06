"""Workshop page images for one map from the ws_shot renders: a 1024x1024 preview icon and 1920x1080 gallery shots, each under 1 MB.

usage: python3 preview/ws_compose.py <map>          (after sh preview/ws_render.sh <map> 1920 1080 2, which also renders the icon)
Reads build/ws/<map>_<k>.png (gallery, in workshop_shots.json order) and build/ws/<map>_icon_0.png; writes out/workshop/<map>/.
Title text: "COUNTER-STRIKE 1.6" and the map's 1.6 name, as on the loading screens (tools/loading.py). No other logos.
"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

M = sys.argv[1]
J = json.load(open('preview/workshop_shots.json'))
OUT = 'out/workshop/' + M
os.makedirs(OUT, exist_ok=True)
FONT = next(f for f in ('C:/Windows/Fonts/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                        'C:/Windows/Fonts/verdanab.ttf', 'C:/Windows/Fonts/arialbd.ttf') if os.path.exists(f))
AMBER = (255, 176, 0)


def grade(im):
    im = ImageEnhance.Contrast(im).enhance(1.08)
    im = ImageEnhance.Color(im).enhance(1.12)
    return im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=40, threshold=2))


def shade(im, top=0.0, bottom=0.0, vignette=0.35):
    """Darkens toward the bottom (and top) for text, plus a soft vignette."""
    w, h = im.size
    t = np.linspace(0, 1, h)[:, None]
    g = np.maximum(bottom * np.clip((t - 0.55) / 0.45, 0, 1) ** 1.6, top * np.clip((0.25 - t) / 0.25, 0, 1) ** 1.6)
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) / np.sqrt(2)
    a = np.clip(g + vignette * np.clip((r - 0.45) / 0.55, 0, 1) ** 1.5, 0, 1)
    return Image.fromarray((np.asarray(im, np.float32) * (1 - a[..., None])).astype(np.uint8))


def fit(text, size, max_w):
    while size > 10:
        f = ImageFont.truetype(FONT, size)
        if f.getlength(text) <= max_w: return f
        size -= 2
    return ImageFont.truetype(FONT, size)


def save(im, path):
    for q in (95, 92, 90, 88, 85, 82, 80):
        im.save(path, quality=q, optimize=True, progressive=True, subsampling=0 if q >= 90 else 2)
        if os.path.getsize(path) < 1000000: break
    print('%s %dx%d %d KB q%d' % (path, im.size[0], im.size[1], os.path.getsize(path) // 1024, q))


# preview icon: shot, bottom shade, title block
icon = grade(Image.open('build/ws/%s_icon_0.png' % M).convert('RGB').resize((1024, 1024), Image.LANCZOS))
icon = shade(icon, bottom=0.88, top=0.2, vignette=0.3)
d = ImageDraw.Draw(icon)
name = 'de_' + M
d.text((56, 790), 'COUNTER-STRIKE 1.6', font=fit('COUNTER-STRIKE 1.6', 46, 900), fill=AMBER, stroke_width=2, stroke_fill=(0, 0, 0))
d.text((52, 970), name, font=fit(name, 128, 912), fill=(255, 255, 255), anchor='ls', stroke_width=3, stroke_fill=(0, 0, 0))
d.rectangle([58, 852, 58 + 140, 858], fill=AMBER)
save(icon, OUT + '/preview_icon.jpg')

# gallery: each shot with a small caption (the first one also carries the title)
cap = J['caption']; small = ImageFont.truetype(FONT, 34)
for k, s in enumerate(J[M]):
    im = grade(Image.open('build/ws/%s_%d.png' % (M, k)).convert('RGB').resize((1920, 1080), Image.LANCZOS))
    im = shade(im, bottom=0.55 if k == 0 else 0.35, vignette=0.28)
    d = ImageDraw.Draw(im)
    if k == 0:
        d.text((72, 860), 'COUNTER-STRIKE 1.6', font=ImageFont.truetype(FONT, 40), fill=AMBER, stroke_width=2, stroke_fill=(0, 0, 0))
        d.text((68, 1020), name, font=ImageFont.truetype(FONT, 96), fill=(255, 255, 255), anchor='ls', stroke_width=3, stroke_fill=(0, 0, 0))
    else:
        d.text((72, 1030), cap.get(s['name'], s['name']), font=small, fill=(240, 240, 240), anchor='ls', stroke_width=2, stroke_fill=(0, 0, 0))
    save(im, '%s/gallery_%d_%s.jpg' % (OUT, k + 1, s['name']))
