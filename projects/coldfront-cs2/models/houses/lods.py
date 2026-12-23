"""renders/lods.jpg: the market house either side of each LOD switch, at 1080p pixel size (left) and enlarged; python lods.py. AI-generated (Claude) for skink52."""
import os, math
from PIL import Image, ImageDraw
import hero, scene

if __name__ == '__main__':
    out = os.environ.get('SHOTS', 'renders'); h = hero.market_house(); T = [h['body'].tris() + h['extra'].tris() + m.tris() for m in h['trim']]; S = []
    for d, pair in ((900, (0, 1)), (2600, (1, 2)), (4525, (2,))):
        for l in pair:
            hero.setup(h, l); z = .15 * d if d < 4000 else 3200; r = math.sqrt(max(d * d - z * z, 1)); px = 720 / d * 640; n = int(px); f = math.degrees(2 * math.atan(n / 2 / 720)); p = out + '/_l.png'      # 720 px per tan unit = FOV 106 across 1920
            scene.shot(p, (-.62 * r, .78 * r, z), (0, 0, 235), f, (n, n), 48); S.append((d, l, Image.open(p).convert('RGB')))
    W = 460; im = Image.new('RGB', (W * len(S), W + 26), (20, 20, 20)); D = ImageDraw.Draw(im)
    for i, (d, l, a) in enumerate(S): b = a.resize((W - 6, W - 6), Image.LANCZOS if a.size[0] > W else Image.NEAREST); im.paste(b, (W * i, 26)); D.text((W * i + 6, 8), 'LOD%d at %d u: %d triangles, %d px tall window enlarged' % (l, d, T[l], a.size[0]), fill=(230, 230, 230))
    im.save(out + '/lods.jpg', quality=90); os.remove(p)
