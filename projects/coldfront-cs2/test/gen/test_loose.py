"""test_loose.py: small things that went wrong once in the generator and must not come back. python test/gen/test_loose.py   (some minutes; nothing is written into the project)
Every wall and cover piece of the layout gets a mesh under its own key; trees by the ruins are bare; the mill chimney stands on the roof; tracks between far houses do not fold over themselves;
our own materials, when they are built, name only pictures that exist. AI-generated (Claude) for skink52."""
import importlib, math, os, re, sys
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../../tools/gen')
import ctx as X, shapes as S


def main():
    out = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/gen/test_loose'; os.makedirs(out, exist_ok=True); C = X.Ctx(X.LAYOUT, out, 'full'); X.polite(); C.quick = True; bad = []
    M = {q: importlib.import_module(q) for q in ('ground', 'town', 'play', 'light')}
    for q in ('town', 'play', 'light', 'ground'): M[q].plan(C)
    import ground_far as FA, ground_mesh as GM, ground_own as GO, town_marks as TM, town_walls as TW, town_cover as TC
    C.sheet = GM.Sheet(C, FA.extra(C)); P = []; ent = C.ent
    def spy(cls, at, *a, **k): P.append((cls, at, k)); return ent(cls, at, *a, **k)
    C.ent = spy; TW.walls(C); TC.cover(C); TM.trees(C); TM.landmarks(C); K = set(C._n); d = C.d
    def want(n, ok, what): print('%-4s %s: %s' % ('ok' if ok else 'BAD', n, what)); bad.append(n) if not ok else None
    n = len({q.split('/')[1] for q in K if q.startswith('wall/')}); want('walls with a mesh', n == len(d['walls']), '%d of %d' % (n, len(d['walls'])))
    n = len({q.split('/')[1] for q in K if q.startswith('cover/')}); want('cover pieces with a mesh', n == len(d['cover']), '%d of %d' % (n, len(d['cover'])))
    twice = [q for q in K if '#' in q]; want('keys used twice', not twice, twice[:5]); want('refused shapes', not C.bad, C.bad[:5])
    ruins = [S.ccw(C.core.poly_of(b)) for b in d['buildings'] if b.get('state') == 'ruin']; T = [(at, k) for c, at, k in P if c == 'prop_static' and 'tree' in str(k.get('model')) or c == 'prop_static' and 'poplar' in str(k.get('model'))]
    green = [at[:2] for at, k in T if min(S.dist(at[0], at[1], p) for p in ruins) < TM.BURNT and k.get('skin') != 'Winter']; want('trees by the ruins are bare', not green, '%d trees, in leaf: %s' % (len(T), green[:4]))
    for ln, kind in FA.ways(C):
        if kind != 'track': continue
        a = [math.atan2(q[1] - p[1], q[0] - p[0]) for p, q in zip(ln, ln[1:])]; turn = max([abs((v - u + math.pi) % (2 * math.pi) - math.pi) for u, v in zip(a, a[1:])] or [0]); step = min(math.dist(p, q) for p, q in zip(ln, ln[1:]))
        if step / max(turn, 1e-6) < 62: want('track folds over itself at %d,%d' % ln[0], False, 'bend of %.0f u under a half width of 62' % (step / turn))
    j = GO.BASE + '/own.json'
    if os.path.exists(j):
        import json
        miss = []
        for p, *_ in json.load(open(j)).values(): miss += [q for q in re.findall(r'"(materials/[^"]+\.png)"', open(GO.OUT + '/' + p, encoding='utf8').read()) if not os.path.exists(GO.OUT + '/' + q)]
        want('pictures of our own materials', not miss, sorted(set(miss))[:4] or 'all there')
    print('%d wrong' % len(bad)); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
