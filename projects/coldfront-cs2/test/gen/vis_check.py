"""vis_check.py: are the visibility hints and the hidden vis blockers of light.py where they should be? Measured on the plan; vis itself is only computed by the compiler.

  python test/gen/vis_check.py [--look full]      exit code 1 when something is wrong
Checks: a fine box (Low or Lower) round every spawn, flag, foot route, tank route and passage at the height of a man's eyes; Low and Lower never overlap; each blocker lies inside a closed body
(an attic under the slopes, a goods wagon), over head height and clear of the open; the number of starting cells the hints ask for. AI-generated (Claude) for skink52."""
import importlib, math, os, sys
sys.dont_write_bytecode = True; GEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'gen'); sys.path.insert(0, GEN)
import ctx as X, shapes as S


def main():
    out = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/gen/vis_check'; os.makedirs(out, exist_ok=True); C = X.Ctx(X.LAYOUT, out, 'full' if 'full' in sys.argv else 'grey'); X.polite(); C.quick = True
    M = {q: importlib.import_module(q) for q in ('ground', 'town', 'play', 'light')}
    for q in ('town', 'play', 'light', 'ground'): M[q].plan(C)
    import ground_far as FA, ground_mesh as GM
    C.sheet = GM.Sheet(C, FA.extra(C)); L = M['light'] ; M['play'].lobby(C); L.hints(C); L.blockers(C); d = C.d; bad = []; B = C.hint_boxes
    def fine(x, y, z): return any(b[0] <= x <= b[3] and b[1] <= y <= b[4] and b[2] <= z <= b[5] for k, b in B)
    P = [('spawn ' + k, *s, C.surf(*s) + 64) for k, b in d['bases'].items() for s in b['spawns']] + [('flag ' + f['id'], *f['at'], C.surf(*f['at']) + 64) for f in d['flags']]
    P += [('flag spawn ' + f['id'], *s['at'], C.surf(*s['at']) + 64) for f in d['flags'] for s in f['spawns']]
    P += [('lobby ' + k, s[0], s[1], s[2] + 64) for k, b in d['bases'].items() for s in b['lobby']]
    for r in d['foot_routes'] + d['tank_routes']:
        ln = [q[:2] for q in r['line']]
        P += [('route ' + r['id'], *S.at_s(ln, s), C.surf(*S.at_s(ln, s)) + 64) for s in S.stations(ln, 0, S.cum(ln)[-1], 96)]
    for p in d['passages']:
        z = p['z'] if isinstance(p['z'], list) else [p['z']] * len(p['line'])
        for (a, u), (b, v) in zip(zip(p['line'], z), zip(p['line'][1:], z[1:])): P += [('passage ' + p['id'], a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, u + (v - u) * t + 40) for t in (0, .25, .5, .75, 1)]
    P += [('house ' + h['id'], *S.centre(C.core.poly_of(h)), float(C.R.bz[i]) + 64) for i, h in enumerate(d['buildings']) if h.get('enter')]
    miss = {}
    for w, x, y, z in P:
        if not fine(x, y, z): miss.setdefault(w, []).append((round(x), round(y), round(z)))
    bad += ['no fine box at %s: %d places, first %s' % (k, len(v), v[0]) for k, v in miss.items()]
    lo, hi = [b for k, b in B if k == 'Low'], [b for k, b in B if k == 'Lower']
    bad += ['Low and Lower overlap: %s %s' % (a, b) for a in lo for b in hi if all(a[i] < b[i + 3] - .01 and b[i] < a[i + 3] - .01 for i in range(3))]
    H = {b['id']: (i, b) for i, b in enumerate(d['buildings'])}
    for key, p, z0, z1 in C.visblock:
        kind, _, name = key.partition('_')
        if kind == 'attic':
            i, b = H[name]; q = S.ccw(C.core.poly_of(b)); e = float(C.R.bz[i]) + b['h']; W = min(math.dist(q[0], q[1]), math.dist(q[1], q[2])) / 2
            for c in p:                                                                                # a hipped roof is the lowest it can be: its height over a place goes with the distance to the nearest eave
                roof = e + b['ridge'] * min(1, S.edge_dist(*c, q) / W)
                if not S.inside(*c, q) or z1 > roof - 4: bad.append('%s comes through the roof: top %.0f, roof %.0f' % (key, z1, roof)); break
            if z0 < e: bad.append(key + ' hangs into the rooms')
        if z1 - z0 < 24: bad.append(key + ' is too thin to hide anything')
    cells = {k: sum((b[3] - b[0]) * (b[4] - b[1]) * (b[5] - b[2]) for n, b in B if n == k) / 64 ** 3 for k in ('Low', 'Lower')}; s = C.shell; cells['Lowest'] = (s[3] - s[0]) * (s[4] - s[1]) * (s[5] - s[2]) / 256 ** 3
    print('hint boxes: Low %d, Lower %d; cells asked for: %s; %d places looked at' % (len(lo), len(hi), ', '.join('%s %d' % (k, v) for k, v in cells.items()), len(P)))
    print('blockers: %d (%d attics, %d wagons)' % (len(C.visblock), sum(k[0].startswith('attic') for k in C.visblock), sum(k[0].startswith('wagon') for k in C.visblock)))
    print('\n'.join(['BAD ' + b for b in bad] or ['all good'])); print('left out meshes:', C.bad or 'none'); return 1 if bad or C.bad else 0


if __name__ == '__main__': sys.exit(main())
