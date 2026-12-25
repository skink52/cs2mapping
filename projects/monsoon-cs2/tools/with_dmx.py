"""Runs one of the repo's own map tools (tools/probefix.py, tools/mapsanity.py ...) on this folder's dmx.py with its compact arrays: the same
result with a fraction of the memory and time (a 248 MB map: probefix 108 s and 6.4 GB -> 12 s and 1.3 GB).

usage: python -I with_dmx.py <tool.py> [its arguments]
AI-generated (Claude) for skink52. The tool finds this dmx already imported, so its own folder's copy is not loaded."""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__))


class CellIndex:
    """triangle ids by 256-u cell of their boxes on two axes; at(p, q) -> ids whose cell holds the point, ascending"""
    def __init__(self, lo, hi, cell=256.0):
        import numpy as np
        self.cell = cell; self.o = lo.min(0); a = np.floor((lo - self.o) / cell).astype(np.int64); b = np.floor((hi - self.o) / cell).astype(np.int64)
        self.n = b.max(0) + 1; w = b - a + 1; k = w[:, 0] * w[:, 1]; who = np.repeat(np.arange(len(lo)), k); r = np.arange(len(who)) - np.repeat(np.cumsum(k) - k, k)
        c = (a[who, 0] + r // w[who, 1]) * self.n[1] + a[who, 1] + r % w[who, 1]
        by = np.argsort(c, kind='stable'); self.ids = who[by]; self.start = np.searchsorted(c[by], np.arange(self.n[0] * self.n[1] + 1))

    def at(self, p, q):
        i, j = int((p - self.o[0]) // self.cell), int((q - self.o[1]) // self.cell)
        if not (0 <= i < self.n[0] and 0 <= j < self.n[1]): return self.ids[:0]
        c = i * self.n[1] + j; return self.ids[self.start[c]:self.start[c + 1]]


def probefix_faces(g):
    """probefix.Faces.first looks through every triangle of the map for each ray: hand it the ones in the ray's cell, in the same order"""
    import numpy as np
    F = g['Faces']; DIRS = g['DIRS']
    def first(s, p, k):
        ax = int(np.argmax(np.abs(DIRS[k]))); o = [a for a in range(3) if a != ax]
        if not hasattr(s, 'cells'): s.cells = {}
        if ax not in s.cells: s.cells[ax] = CellIndex(s.lo[:, o], s.hi[:, o])
        c = s.cells[ax].at(p[o[0]], p[o[1]]); lo, hi = s.lo[c], s.hi[c]
        sel = c[(lo[:, o[0]] <= p[o[0]]) & (p[o[0]] <= hi[:, o[0]]) & (lo[:, o[1]] <= p[o[1]]) & (p[o[1]] <= hi[:, o[1]])]
        if not len(sel): return None
        # from here on probefix's own lines (Moeller-Trumbore)
        d = DIRS[k]; T0 = s.T[sel, 0]; e1 = s.e1[sel]; e2 = s.e2[sel]
        h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h); ok = np.abs(a) > 1e-9; f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
        sv = p - T0; u = f * np.einsum('ij,ij->i', sv, h); q = np.cross(sv, e1); v = f * (q @ d); t = f * np.einsum('ij,ij->i', e2, q)
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-3)
        if not hit.any(): return None
        i = np.where(hit)[0][np.argmin(t[hit])]
        return float(t[i]), float(s.N[sel[i]] @ d)
    F.first = first


def mapsanity_rays(g):
    """mapsanity.ray_escapes tests every triangle for each of its six axis rays: hand it the ones in the ray's cell"""
    slow = g['ray_escapes']; AX = tuple(slow.__defaults__[0]); memo = {}
    def ray_escapes(T, p, dirs=AX):
        if len(T) < 2000 or any(tuple(d) not in AX for d in dirs): return slow(T, p, dirs)
        k = id(T)
        if k not in memo:
            memo.clear(); lo, hi = T.min(1) - 0.01, T.max(1) + 0.01
            memo[k] = (T, [CellIndex(lo[:, o], hi[:, o]) for o in ([1, 2], [0, 2], [0, 1])])
        out = []
        for d in dirs:
            ax = [abs(v) for v in d].index(1); o = [a for a in range(3) if a != ax]; c = memo[k][1][ax].at(p[o[0]], p[o[1]])
            if not len(c) or slow(T[c], p, (d,)): out.append(tuple(__import__('numpy').asarray(d, float)))
        return out
    g['ray_escapes'] = ray_escapes


PATCH = {'probefix.py': probefix_faces, 'mapsanity.py': mapsanity_rays}


def main():
    tool = os.path.abspath(sys.argv[1]); sys.argv = sys.argv[1:]
    sys.path.insert(0, HERE); import dmx; dmx.COMPACT = True; sys.path.pop(0)
    sys.path.insert(0, os.path.dirname(tool))
    fix = PATCH.get(os.path.basename(tool))
    if fix is None: runpy.run_path(tool, run_name='__main__'); return
    # the tool's definitions, the faster part, then its `if __name__ == '__main__'` block
    import ast, types
    with open(tool, encoding='utf-8') as f: t = ast.parse(f.read(), tool)
    m = types.ModuleType('__main__'); m.__file__ = tool; sys.modules['__main__'] = m; g = m.__dict__
    last = t.body.pop(); assert isinstance(last, ast.If), tool
    exec(compile(t, tool, 'exec'), g); fix(g); exec(compile(ast.Module([last], []), tool, 'exec'), g)


if __name__ == '__main__': main()
