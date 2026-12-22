"""grey-box sheets: python grey.py -> renders/greybox_*.png"""
import sys, os; import gs_air, west, east, copy; import numpy as np, geo, gs_view as V
G = V.flat((.42, .44, .40), .7)
def asm(M, tags=('stub_l', 'disc')):
    k = M.body(); m = k.mesh(0, .12); out = [m]; p = M.the_prop().mesh(0, .05)
    for i, c in enumerate(M.INFO['props']): q = copy.deepcopy(p); R = geo.rot('x', 20 + 31 * i); q.V = q.V @ R.T + c; q.N = q.N @ R.T; out.append(q)
    for m in out: keep = ~np.isin(m.G, tags); m.F = m.F[keep]
    return out
def views(ms, sh, W=900, H=560): return V.shots([(m, np.zeros((len(m.V), 2)), G) for m in ms], sh, W, H, gz=None)
if __name__ == '__main__':
    D = 2600
    for n, M in (('w', west), ('e', east)):
        ms = asm(M); print(n, [len(m.F) for m in ms[:2]], sum(len(m.F) for m in ms), ms[0].V.min(0), ms[0].V.max(0))
        t = views(ms, [('left', (0, D, 30), (0, 0, 30), 24), ('front', (D, 0, 20), (0, 0, 30), 24), ('below', (0.01, 1, -D), (0, 0, 0), 26), ('from the town', (300, 1900, -1900), (0, 0, 0), 24), ('three-quarter', (900, 900, 250), (30, 0, 20), 46), ('rear left', (-900, 800, -300), (-40, 0, 20), 46)])
        V.sheet(t, sys.argv[1] + '/grey_%s.png' % n, 2)
