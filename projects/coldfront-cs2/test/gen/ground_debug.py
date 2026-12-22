"""ground_debug.py: pieces of the ground sheet near a place, before writing: python ground_debug.py x,y,r [x,y,r ...]. AI-generated (Claude) for skink52."""
import os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/tools/gen')
import ctx as X, shapes as S, ground, ground_mesh as M, town, play, light
C = X.Ctx(out='D:/work/warfare3/gen/ground/tmp', look='full', log=lambda s: None); X.polite(); C.quick = False
for m in (town, play, light, ground): m.plan(C)
ask = [tuple(float(v) for v in a.split(',')) for a in sys.argv[1:]]


def build(self, look):
    P = self.pieces(); V, keep = self.mend(P); print(self.n)
    for x, y, r in ask:
        print('--', x, y)
        for q, k in keep:
            c = [V[i] for i in k]; b = S.bounds(c)
            if b[0] < x + r and b[2] > x - r and b[1] < y + r and b[3] > y - r: print(q.cls, q.fr.road['tag'] if isinstance(q.fr, M.Strip) else q.fr, round(S.area(c), 1), k,
                    [(round(a, 2), round(b, 2)) for a, b in c])
        for p, c in self.over: print('left out', round(S.area(c), 1), [(round(a, 2), round(b, 2)) for a, b in c])
    raise SystemExit


M.Sheet.build = build; ground.build(C)
