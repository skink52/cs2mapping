"""heights.py: what is every climb of mg_coldfront worth? For each upper floor, covered way and gun hill: what one sees from its windows, and from where it is seen.

  python tools/heights.py layout.json [--json out.json]      NO_GPU=1 runs it on the processor
flags = share of a flag's circle seen; road = length of tank road seen within 2,500 u; ground = share of all walkable ground within 2,500 u seen; crossings = bridges and ring gates seen;
price = share of the places it sees within 1,500 u (that is where fire can come back from) and the four sides it cannot see. Grey boxes, no inside walls. AI-generated (Claude) for skink52."""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import layout_core as C


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('layout'); ap.add_argument('--json'); a = ap.parse_args(); D = json.load(open(a.layout, encoding='utf8')); L = C.Layout(a.layout); R = C.Raster(L); S = C.Sight(R); W = C.Walk(R)
    P = W.P[W.layer == 0]; P = P[(np.arange(len(P)) % 7) == 0] + (0, 0, 54); B = D['buildings']; H = {}
    for x, y, z, i in R.windows: H.setdefault(B[i]['id'], []).append((x, y, z))
    for w in D.get('sky_ways', []):
        p, q = np.array(w['from'], float), np.array(w['to'], float); u = (q - p) / math.dist(p, q); v = np.array((-u[1], u[0])) * (w['w'] / 2 + 6); H[w['id']] = [(*(p + u * k + e * v), w['floor'] + 60) for k in (60, 160, 260, 360) for e in (1, -1)]
    for r in D['rooms']: H[r['id']] = [(w[0], w[1], r['floor'] + 60) for w in r['windows']] or [(sum(r['box'][::2]) / 2, sum(r['box'][1::2]) / 2, r['floor'] + 60)]
    for g in D['aa']: x, y = g['at'][:2]; H[g['id']] = [(x + dx, y + dy, float(R.at(R.lo, x + dx, y + dy)) + 60) for dx, dy in ((110, 0), (-110, 0), (0, 110), (0, -110))]
    road = np.vstack([C.resample(np.array(r['line'], float)[:, :2], 64)[0] for r in D['roads'] if r.get('tank')]); road = np.c_[road, [float(R.at(R.lo, *q)) + 60 for q in road]]
    X = [(b['id'], np.array(b['line'], float)[:, :2].mean(0)) for b in D['bridges'] if b['kind'] != 'blown'] + [('blown bridge', np.array((-424., 2690.)))] + [(r['id'].replace('gate_room', 'town gate'), np.array(r['box'], float).reshape(2, 2).mean(0)) for r in D['rooms']]
    out = {}
    for n, e in H.items():
        E = np.array(e, float); c = E[:, :2].mean(0); d = np.hypot(*(P[:, :2] - c).T); near = (d < 2500) & (d > 100); m = S.matrix(E, P[near]); see = m.any(0); dn = d[near]; f = {}
        for g in D['flags']:
            k = np.hypot(*(P[:, :2] - np.array(g['at'][:2])).T) < g['r']
            s = S.matrix(E, P[k]).any(0).mean()
            if s > .04: f[g['id']] = round(float(s) * 100)
        dr = np.hypot(*(road[:, :2] - c).T) < 2500; rs = S.matrix(E, road[dr]).any(0); cr = [i for i, q in X if S.matrix(E, np.array([(*q, float(R.at(R.lo, *q)) + 60)]))[:, 0].any()]
        th = (np.degrees(np.arctan2(P[near][:, 1] - c[1], P[near][:, 0] - c[0])) + 22.5) % 360 // 45; names = ('E', 'NE', 'N', 'NW', 'W', 'SW', 'S', 'SE'); far = dn > 350; blind = [names[k] for k in range(8) if (far & (th == k)).any() and see[far & (th == k)].mean() < .04]
        out[n] = dict(at=[int(v) for v in c], windows=len(E), flags=f, road=int(rs.sum() * 64), ground=round(float(see.mean()) * 100, 1), crossings=cr, near_share=round(float((dn[see] < 1500).mean()) * 100) if see.any() else 0, blind=blind)
    for n, o in sorted(out.items()): print('%-14s %2d eyes  flags %-28s road %5d  ground %4.1f %%  crossings %s  blind %s' % (n, o['windows'], ' '.join('%s %d%%' % q for q in o['flags'].items()) or '-', o['road'], o['ground'], ', '.join(o['crossings']) or '-', ' '.join(o['blind'])))
    if a.json: json.dump(out, open(a.json, 'w'), indent=1)


if __name__ == '__main__': main()
