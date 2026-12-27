"""play_report.py: reads what play_measure.py wrote and says in words and on a plan where the map is weak (simulated). AI-generated (Claude) for skink52.

  python tools/play_report.py <DIR of play_measure.py> [--layout ...] [--title "v17"]     -> report.json, report.txt, plan.jpg
"""
import argparse, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont


def inside(X, Y, p):
    p = np.asarray(p, float)[:, :2]; q = np.roll(p, -1, 0); r = np.zeros(np.shape(X), bool)
    for (x0, y0), (x1, y1) in zip(p, q):
        with np.errstate(divide='ignore', invalid='ignore'): r ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return r


def poly(o):
    if 'poly' in o: return np.array(o['poly'], float)[:, :2]
    if 'box' in o: x0, y0, x1, y1 = o['box']; return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
    a = math.radians(o.get('yaw', 0)); w, d = o['size'][0] / 2, o['size'][1] / 2; c, s = math.cos(a), math.sin(a)
    return np.array([(o['at'][0] + x * c - y * s, o['at'][1] + x * s + y * c) for x, y in ((-w, -d), (w, -d), (w, d), (-w, d))])


class Rep:
    def __init__(self, d, layout):
        self.d = d; self.L = L = json.load(open(layout, encoding='utf8')); z = np.load(d + '/measure.npz'); self.__dict__.update({k: z[k] for k in z.files}); t = np.load(d + '/traffic.npz'); self.heat = t['heat']; self.flow = {k.replace('_', '-'): t[k] for k in t.files if k != 'heat'}
        self.R = json.load(open(d + '/routes.json')); self.F = {f['id']: np.array(f['at'][:2], float) for f in L['flags']}; self.rad = {f['id']: f['r'] for f in L['flags']}; self.Bs = {k: np.array(v['at'][:2], float) for k, v in L['bases'].items()}
        self.kill = [poly(dict(poly=v['kill_zone']['poly'])) if isinstance(v.get('kill_zone'), dict) and 'poly' in v['kill_zone'] else None for v in L['bases'].values()]
        self.names = [(b['id'] + ' ' + b.get('note', '').split(',')[0][:34], np.array(b['at'] if 'at' in b else poly(b).mean(0), float)) for b in L['buildings']]
        P = self.P; self.D = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1]).astype(np.float32); self.cellof = {}
        from scipy.spatial import cKDTree
        self.kt = cKDTree(P * (1, 1, 2)); self.home = np.zeros(len(P), bool)
        for k, b in self.Bs.items(): self.home |= np.hypot(P[:, 0] - b[0], P[:, 1] - b[1]) < 1250

    def where(self, x, y): n, p = min(self.names, key=lambda q: math.hypot(q[1][0] - x, q[1][1] - y)); f = min(self.F, key=lambda k: math.hypot(self.F[k][0] - x, self.F[k][1] - y)); return '%s, %d u from it; flag %s %d u' % (n, math.hypot(p[0] - x, p[1] - y), f, math.hypot(self.F[f][0] - x, self.F[f][1] - y))

    def locks(self, far=1500, need=560, first=2700):
        """for each side and flag: the place from which most of the ways there are seen for `need` u or more"""
        out = []; P = self.P; can = (self.S & 1 > 0) & (self.D < far); allow = ~self.home
        for key, fl in self.flow.items():
            s, t = key.split('-')
            if s not in self.Bs: continue
            X = self.X[fl[:, 1]]; q = (np.hypot(*(X[:, :2] - self.F[t]).T) > 650) & (np.hypot(*(X[:, :2] - self.Bs[s]).T) > (first if t not in dict(west='A', east='E')[s] else 1300)); tr = fl[q, 0]; near = self.kt.query(X[q] * (1, 1, 2))[1]
            if not len(near): continue
            n = int(fl[:, 0].max()) + 1; share = np.zeros(len(P))
            for i in range(n):
                k = near[tr == i]
                if len(k): share += can[:, k].sum(1) * 64 >= need
            share /= n; share[~allow] = 0; left = np.ones(len(P), bool)
            for _ in range(3):
                j = int(np.argmax(np.where(left, share + 1e-4 * can.sum(1) / 100, -1)))
                if share[j] < .5: break
                out.append(dict(way=key, share=round(float(share[j]), 2), at=P[j].round().tolist(), floor=int(self.floor[j]), cover=round(self.headonly(j)[0], 2), place=self.where(*P[j][:2]))); left &= self.D[j] > 600
        return sorted(out, key=lambda o: -o['share'])

    def headonly(self, j, far=2500):
        q = (self.D[:, j] < far) & (self.D[:, j] > 250); v = self.S[q, j]; n = (v > 0).sum(); return (float((v == 2).sum() / n) if n else 0.0, int(n))

    def heads(self):
        """posts that see much and show only a head"""
        see = ((self.S > 0) & (self.D < 2500)).sum(1); r = np.array([self.headonly(j) for j in range(len(self.P))]); ok = (r[:, 0] > .6) & (see > np.percentile(see, 80)) & (r[:, 1] > 60) & ~self.home; out = []; left = ok.copy()
        while left.any() and len(out) < 14: j = int(np.argmax(np.where(left, see * r[:, 0], -1))); out.append(dict(at=self.P[j].round().tolist(), head_only=round(r[j, 0], 2), sees=int(see[j]), place=self.where(*self.P[j][:2]))); left &= self.D[j] > 350
        return out

    def long(self, least=2300):
        w = np.zeros(len(self.P)); k = self.kt.query(self.X * (1, 1, 2))[1]; np.add.at(w, k, self.heat); M = np.where((self.S & 1 > 0) & (self.D > least) & ~self.home[:, None] & ~self.home[None], np.sqrt(w[None] + 1) * np.sqrt(w[:, None] + 1), 0); out = []
        for _ in range(12):
            i, j = np.unravel_index(int(M.argmax()), M.shape)
            if M[i, j] <= 0: break
            out.append(dict(a=self.P[i].round().tolist(), b=self.P[j].round().tolist(), len=int(self.D[i, j]), pa=self.where(*self.P[i][:2]), pb=self.where(*self.P[j][:2]))); n1, n2 = self.D[i] < 500, self.D[j] < 500; M[np.ix_(n1, n2)] = 0; M[np.ix_(n2, n1)] = 0
        pairs = self.D[(self.S & 1) > 0]; return out, dict(over_2000=round(float((pairs > 2000).mean()), 4), over_3000=round(float((pairs > 3000).mean()), 4))

    def rings(self):
        """how many separate ways cross the edge of each flag circle, and how wide"""
        out = {}; X = self.X; reach = np.ones(len(X), bool)
        for k, c in self.F.items():
            d = np.hypot(*(X[:, :2] - c).T); q = np.abs(d - self.rad[k] - 30) < 14; A = np.degrees(np.arctan2(X[q, 1] - c[1], X[q, 0] - c[0])) % 360; z = X[q, 2]; ways = []
            for f in np.unique(self.Xfloor[q]):
                a = np.sort(A[self.Xfloor[q] == f])
                if len(a) < 2: continue
                gap = np.degrees(26 / self.rad[k]); cut = np.nonzero(np.diff(a) > gap)[0]; seg = np.split(a, cut + 1)
                if len(seg) > 1 and a[0] + 360 - a[-1] < gap: seg[0] = np.r_[seg[-1] - 360, seg[0]]; seg = seg[:-1]
                ways += [(int(f), round(float(s.mean()) % 360), round(math.radians(s[-1] - s[0]) * self.rad[k] + 16)) for s in seg]
            out[k] = [dict(floor=['ground', 'up', 'below'][f], dir=a, width=w) for f, a, w in sorted(ways, key=lambda w: -w[2]) if w >= 40]
        return out

    def houses(self):
        out = []; X = self.X
        for b in self.L['buildings']:
            if not b.get('enter'): continue
            p = poly(b); c = p.mean(0); q = c + (p - c) * .97; i = inside(X[:, 0], X[:, 1], q); o = ~inside(X[:, 0], X[:, 1], c + (p - c) * 1.06) & (np.hypot(*(X[:, :2] - c).T) < 900)
            g = i & (self.Xfloor == 0); m = np.zeros(self.top.shape, bool)
            if not g.any(): out.append(dict(id=b['id'], exits=0, cells=int(i.sum()))); continue
            band = ~inside(X[:, 0], X[:, 1], c + (p - c) * .9) & inside(X[:, 0], X[:, 1], c + (p - c) * 1.03) & (self.Xfloor == 0); u, v = ((X[band, 0] - self.x0) // 16).astype(int), ((X[band, 1] - self.y0) // 16).astype(int)
            # an exit is a piece of the house's edge a man walks across
            e = np.zeros(self.top.shape, bool); xx, yy = self.x0 + (np.arange(e.shape[0]) + .5) * 16, self.y0 + (np.arange(e.shape[1]) + .5) * 16; a, d = np.meshgrid(xx, yy, indexing='ij'); from_line = np.full(e.shape, 1e9)
            for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)): L2 = (x1 - x0) ** 2 + (y1 - y0) ** 2; t = np.clip(((a - x0) * (x1 - x0) + (d - y0) * (y1 - y0)) / L2, 0, 1); from_line = np.minimum(from_line, np.hypot(a - x0 - t * (x1 - x0), d - y0 - t * (y1 - y0)))
            walk = np.zeros(e.shape, bool); k = self.Xfloor == 0; walk[((X[k, 0] - self.x0) // 16).astype(int), ((X[k, 1] - self.y0) // 16).astype(int)] = True
            lab, n = ndi.label(walk & (from_line < 13), np.ones((3, 3))); out.append(dict(id=b['id'], note=b.get('note', '')[:50], exits=int(n), at=c.round().tolist(), up=int((i & (self.Xfloor == 1)).sum()), used=int(self.heat[i].sum())))
        return out

    def idle(self, r=170):
        """ground a man can stand on and no way passes within r"""
        n = self.top.shape; use = np.zeros(n); u, v = ((self.X[:, 0] - self.x0) // 16).astype(int), ((self.X[:, 1] - self.y0) // 16).astype(int); np.add.at(use, (u, v), self.heat); m = np.zeros(n, bool); m[u, v] = True; far = ndi.distance_transform_edt(use == 0) * 16 > r; lab, k = ndi.label(ndi.binary_opening(m & far, np.ones((3, 3)))); size = ndi.sum(m, lab, range(1, k + 1)) * 256; out = []
        for i in np.argsort(-size)[:16]:
            if size[i] < 60000: break
            a, b = ndi.center_of_mass(lab == i + 1); x, y = self.x0 + a * 16, self.y0 + b * 16; out.append(dict(at=[round(x), round(y)], area=int(size[i]), place=self.where(x, y)))
        self.idle_mask = m & far; return out, round(float((m & far).sum() / m.sum()), 3)

    def cover(self):
        """longest stretch of each way more than 130 u from anything that stops a bullet at chest height is not measured here; share of each way a tank sees is in routes.json"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('dir'); ap.add_argument('--layout', default=ROOT + '/data/layout_blockout.json'); ap.add_argument('--title', default=''); a = ap.parse_args(argv)
    r = Rep(a.dir, a.layout); idle, share = r.idle(); lng, frac = r.long(); O = dict(rings=r.rings(), houses=r.houses(), locks=r.locks(), heads=r.heads(), long=lng, long_share=frac, idle=idle, idle_share=share, stuck=len(r.stuck)); json.dump(O, open(a.dir + '/report.json', 'w'), indent=1); T = []
    for k, w in r.R.items(): T.append('%s: %s' % (k, ' | '.join('%d u %s s new %.2f width %d narrow %d at %s dash %d%s%s tank %d%% eyes %d' % (q['len'], q['sec'], q['new'], q['width'], q['narrow'], q['narrow_at'][:2], q['dash'], ' via ' + '+'.join(q['via']) if q['via'] else '', ' below' if q['below'] > .1 else '', 100 * q['by_tank'], q['eyes']) for q in w)))
    T.append(''); T += ['circle %s: %s' % (k, ', '.join('%s %d deg %d u' % (w['floor'], w['dir'], w['width']) for w in v)) for k, v in O['rings'].items()]; T.append(''); T += ['lock %(way)s %(share).2f at %(at)s floor %(floor)d head-only %(cover).2f: %(place)s' % q for q in O['locks'][:40]]; T.append(''); T += ['head post %(at)s only head %(head_only).2f sees %(sees)d: %(place)s' % q for q in O['heads']]; T.append(''); T += ['long %(len)d %(a)s %(pa)s  <->  %(b)s %(pb)s' % q for q in lng]; T.append(str(frac)); T.append(''); T += ['idle %(area)d u2 at %(at)s: %(place)s' % q for q in idle]; T.append('idle share %s' % share); T.append(''); T += ['house %s' % q for q in O['houses']]; T.append('stuck cells %d' % len(r.stuck))
    open(a.dir + '/report.txt', 'w', encoding='utf8').write('\n'.join(T)); print('\n'.join(T))


if __name__ == '__main__': sys.exit(main())
