"""Text images for stencils (part of mg_monsoon's mv_geo.py): fonts of the PC, nothing downloaded. AI-generated (Claude) for skink52."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from tankgl import fbm

FONTS = [r'C:\Windows\Fonts', '/usr/share/fonts/truetype/dejavu']


def font(names, size):
    for n in names:
        for d in FONTS:
            p = os.path.join(d, n)
            if os.path.exists(p):
                try: return ImageFont.truetype(p, size)
                except Exception: pass
    return ImageFont.load_default()


STENCIL = ['impact.ttf', 'arialbd.ttf', 'DejaVuSansCondensed-Bold.ttf']
SANS = ['arialbd.ttf', 'DejaVuSansCondensed-Bold.ttf']
SERIF = ['georgiab.ttf', 'DejaVuSerif-Bold.ttf']


def text_img(lines, w=512, h=128, color=(0.92, 0.90, 0.85), fonts=STENCIL, rough=True, size=None, align='c'):
    """RGBA 0..1 image of centred lines of text, optionally weathered like a hand stencil"""
    im = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(im)
    n = len(lines)
    fs = size or int(h / (n + 0.4) * 0.8)
    f = font(fonts, fs)
    for i, t in enumerate(lines):
        bb = d.textbbox((0, 0), t, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        f2 = f
        if tw > w * 0.92:
            f2 = font(fonts, int(fs * (w * 0.92) / max(tw, 1))); bb = d.textbbox((0, 0), t, font=f2); tw, th = bb[2] - bb[0], bb[3] - bb[1]
        y = (i + 0.5) * h / n - th / 2 - bb[1]
        x = (w - tw) / 2 - bb[0] if align == 'c' else (8 - bb[0] if align == 'l' else w - tw - 8 - bb[0])
        d.text((x, y), t, fill=255, font=f2)
    a = np.asarray(im, np.float32) / 255.0
    if rough:
        yy, xx = np.mgrid[0:h, 0:w]
        n1 = fbm(xx * 0.05, yy * 0.05, 1.0, 3, seed=5)
        a = a * np.clip(0.78 + 0.45 * n1, 0, 1)
        a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255
    rgba = np.zeros((h, w, 4), np.float32); rgba[..., :3] = color; rgba[..., 3] = a
    return rgba
