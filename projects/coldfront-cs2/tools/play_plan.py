"""play_plan.py: draws what play_measure.py found on the plan of the map (processor only). AI-generated (Claude) for skink52.

  python tools/play_plan.py <DIR of play_measure.py> --out x.jpg [--box x0,y0,x1,y1] [--px 0.25] [--show ways,eyes,idle,locks,names,spawns,tank] [--marks marks.json]
marks.json: {"title": .., "legend": [[colour, text], ..], "marks": [{"n": 1, "at": [x,y], "r": 200, "colour": "#d22", "text": ".."}], "lines": [{"line": [[x,y],..], "colour": "#0a0", "w": 6, "dash": true}], "polys": [...]}
"""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont
from play_report import Rep, poly, ROOT


def font(n, bold=False): return ImageFont.truetype('C:/Windows/Fonts/%s.ttf' % ('segoeuib' if bold else 'segoeui'), n)


class Plan:
    def __init__(self, d, layout, box, px):
        self.r = Rep(d, layout); self.box = box; self.px = px; r = self.r; x0, y0, x1, y1 = box; self.W, self.H = int((x1 - x0) * px), int((y1 - y0) * px)
        X = np.clip(((x0 + (np.arange(self.W) + .5) / px - r.x0) / 16).astype(int), 0, r.top.shape[0] - 1); Y = np.clip(((y1 - (np.arange(self.H) + .5) / px - r.y0) / 16).astype(int), 0, r.top.shape[1] - 1); self.ix = np.ix_(X, Y)
        h = np.where(np.isfinite(r.top), r.top, 0) - r.terr; walk = np.zeros(r.top.shape, bool); k = r.Xfloor == 0; walk[((r.X[k, 0] - r.x0) // 16).astype(int), ((r.X[k, 1] - r.y0) // 16).astype(int)] = True; self.walk = walk
        im = np.full(r.top.shape + (3,), (214, 216, 208), np.uint8); im[~walk] = (150, 152, 146); im[(h > 20) & ~walk] = (120, 118, 112); im[h > 100] = (92, 88, 84); im[(h > 200)] = (74, 70, 68)
        g = np.gradient(ndi.gaussian_filter(r.terr, 2)); im = np.clip(im.astype(float) * (1 + np.clip((g[0] - g[1])[..., None] * .05, -.2, .2)), 0, 255).astype(np.uint8); self.base = im; self.im = None

    def pic(self, a): return Image.fromarray(np.transpose(a[self.ix], (1, 0) + tuple(range(2, a.ndim))))
    def p(self, q): return ((q[0] - self.box[0]) * self.px, (self.box[3] - q[1]) * self.px)

    def start(self, tint=None): self.im = self.pic(self.base).convert('RGB').resize((self.W, self.H)); self.d = ImageDraw.Draw(self.im, 'RGBA')

    def heat(self, val, lo, hi, alpha=150):
        """a value for each place, painted on the ground: green over yellow to red"""
        r = self.r; from scipy.spatial import cKDTree
        g = r.floor == 0; t = cKDTree(r.P[g][:, :2]); u, v = np.nonzero(self.walk); d, k = t.query(np.c_[r.x0 + (u + .5) * 16, r.y0 + (v + .5) * 16]); q = np.clip((val[g][k] - lo) / (hi - lo), 0, 1); im = self.base.copy(); c = np.array([(60, 150, 70), (235, 205, 70), (205, 45, 35)], float); a = q * 2; i = np.minimum(a.astype(int), 1); f = (a - i)[:, None]; col = c[i] * (1 - f) + c[i + 1] * f; m = alpha / 255; im[u, v] = (im[u, v] * (1 - m) + col * m).astype(np.uint8); self.im = self.pic(im).convert('RGB'); self.d = ImageDraw.Draw(self.im, 'RGBA')

    def layout(self, names=True):
        L = self.r.L
        for b in L['buildings']:
            q = [self.p(v) for v in poly(b)]; self.d.polygon(q, fill=(196, 132, 86, 235) if b.get('enter') else (84, 80, 78, 235), outline=(30, 30, 30, 255))
            for w in b.get('doors') or []: x, y = self.p(w[:2]); s = max(2, 22 * self.px); self.d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 236, 120, 255), outline=(60, 50, 20, 255))
        for c in L['canopies']: self.d.polygon([self.p(v) for v in poly(c)], outline=(150, 110, 60, 255))
        for t in L['tank_routes']: self.d.line([self.p(v) for v in t['line']] + ([self.p(t['line'][0])] if t.get('loop') else []), fill=(230, 120, 20, 90), width=max(2, int(200 * self.px)), joint='curve')
        self.d.line([self.p(v) for v in L['boundary']] + [self.p(L['boundary'][0])], fill=(130, 20, 20, 255), width=max(2, int(12 * self.px)))
        for f in L['flags']: x, y = self.p(f['at']); s = f['r'] * self.px; self.d.ellipse((x - s, y - s, x + s, y + s), outline=(20, 20, 20, 255), width=max(2, int(12 * self.px)))
        if names:
            for b in L['buildings']:
                x, y = self.p(poly(b).mean(0)); self.text((x, y), b['id'].replace('sh_', ''), 11 if self.px < .3 else 15)
        for f in L['flags']: self.badge(f['at'], f['id'], (20, 20, 20), 26 if self.px < .3 else 34)

    def text(self, xy, s, n=14, fill=(20, 20, 20), bold=False, bg=(255, 255, 255, 200), anchor='mm'):
        f = font(n, bold); q = self.d.textbbox(xy, s, font=f, anchor=anchor); self.d.rectangle((q[0] - 3, q[1] - 1, q[2] + 3, q[3] + 1), fill=bg); self.d.text(xy, s, font=f, fill=fill, anchor=anchor)

    def badge(self, at, s, col, n=26):
        x, y = self.p(at); r = n * .72; self.d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(col) + (255,), outline=(255, 255, 255, 255), width=3); self.d.text((x, y), s, font=font(n, True), fill=(255, 255, 255), anchor='mm')

    def line(self, L, col, w=5, dash=False, arrow=False):
        q = [self.p(v) for v in L]; c = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(col, str) else tuple(col)
        if not dash: self.d.line(q, fill=c + (235,), width=w, joint='curve')
        else:
            for a, b in zip(q, q[1:]):
                l = math.hypot(b[0] - a[0], b[1] - a[1]); n = max(1, int(l / 14))
                for i in range(n): t, u = i / n, (i + .55) / n; self.d.line((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u), fill=c + (235,), width=w)
        if arrow: a, b = q[-2], q[-1]; t = math.atan2(b[1] - a[1], b[0] - a[0]); s = w * 2.6; self.d.polygon([(b[0] + s * math.cos(t), b[1] + s * math.sin(t)), (b[0] + s * math.cos(t + 2.4), b[1] + s * math.sin(t + 2.4)), (b[0] + s * math.cos(t - 2.4), b[1] + s * math.sin(t - 2.4))], fill=c + (255,))

    def ways(self, keys=None, w=4):
        C = dict(west='#1f5fbf', east='#c0261f'); O = '#2b7a3d'
        for k, v in self.r.R.items():
            if keys and k not in keys: continue
            for q in v: self.line(q['line'], C.get(k.split('-')[0], O), w)

    def marks(self, M):
        for q in M.get('polys', []): c = q['colour']; c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)); self.d.polygon([self.p(v) for v in q['poly']], fill=c + (q.get('a', 90),), outline=c + (255,))
        for q in M.get('lines', []): self.line(q['line'], q['colour'], q.get('w', 6), q.get('dash', False), q.get('arrow', False))
        for q in M.get('marks', []):
            c = tuple(int(q.get('colour', '#c01818')[i:i + 2], 16) for i in (1, 3, 5))
            if q.get('r'): x, y = self.p(q['at']); s = q['r'] * self.px; self.d.ellipse((x - s, y - s, x + s, y + s), outline=c + (255,), width=5)
            if 'n' in q: self.badge(q.get('label', q['at']), str(q['n']), c, 24)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('dir'); ap.add_argument('--out', required=True); ap.add_argument('--layout', default=ROOT + '/data/layout_blockout.json'); ap.add_argument('--box', default='-5000,-4000,5000,4000'); ap.add_argument('--px', type=float, default=.24); ap.add_argument('--show', default='ways'); ap.add_argument('--keys', default=''); ap.add_argument('--marks', default=''); ap.add_argument('--nonames', action='store_true')
    a = ap.parse_args(argv); P = Plan(a.dir, a.layout, [float(v) for v in a.box.split(',')], a.px); r = P.r; S = a.show.split(',')
    if 'eyes' in S: P.heat(((r.S > 0) & (r.D < 2500)).sum(0) * 96 * 96 / 1e6, .4, 3.2)
    elif 'tank' in S: P.heat((r.TS > 0).sum(0).astype(float), 0, 14)
    else: P.start()
    if 'idle' in S:
        r.idle(); u, v = np.nonzero(r.idle_mask); im = P.base.copy(); im[u, v] = (120, 130, 190); P.im = P.pic(im).convert('RGB'); P.d = ImageDraw.Draw(P.im, 'RGBA')
    P.layout(not a.nonames)
    if 'ways' in S: P.ways([k for k in a.keys.split(',') if k] or None, max(2, int(16 * a.px)))
    if a.marks: P.marks(json.load(open(a.marks, encoding='utf8')))
    P.im.save(a.out, quality=90); print(a.out, P.im.size)


if __name__ == '__main__': sys.exit(main())
