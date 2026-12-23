"""Small polygon mesh with UVs, tint and layers. A face: points (CCW from outside), uvs, material key, layer, tint. AI-generated (Claude) for skink52."""
import numpy as np

LAYERS = ('body', 'extra', 'trim', 'glass')     # body = closed world mesh; extra = dormer roofs, world mesh too (they need the roof's tint); trim = model with LODs; glass = see-through panes


class Mesh:
    def __init__(self):
        self.P, self.UV, self.mat, self.layer, self.tint, self.sm, self.tag = [], [], [], [], [], [], []

    def add(self, pts, uvs, mat, layer='trim', tint=(1, 1, 1), sm=0, tag=''):
        """sm: smoothing group, 0 = flat"""
        self.P.append(np.asarray(pts, float)); self.UV.append(np.asarray(uvs, float)); self.mat.append(mat)
        self.layer.append(layer); self.tint.append(tuple(tint)); self.sm.append(sm); self.tag.append(tag)

    def merge(self, o):
        for k in ('P', 'UV', 'mat', 'layer', 'tint', 'sm', 'tag'): getattr(self, k).extend(getattr(o, k))
        return self

    def map(self, fn):
        if not self.P: return self
        n = [len(p) for p in self.P]; V = fn(np.vstack(self.P)); i = np.cumsum([0] + n)
        self.P = [V[i[k]:i[k + 1]] for k in range(len(n))]
        return self

    def select(self, layer=None, tag=None):
        m = Mesh()
        for i in range(len(self.P)):
            if (layer is None or self.layer[i] == layer) and (tag is None or self.tag[i] == tag):
                m.add(self.P[i], self.UV[i], self.mat[i], self.layer[i], self.tint[i], self.sm[i], self.tag[i])
        return m

    def tris(self):
        return sum(len(p) - 2 for p in self.P)

    def bounds(self):
        V = np.vstack(self.P); return V.min(0), V.max(0)

    def normals(self):
        out = []
        for p in self.P:
            n = np.zeros(3)
            for k in range(len(p)): n += np.cross(p[k] - p[0], p[(k + 1) % len(p)] - p[0])
            l = np.linalg.norm(n); out.append(n / l if l > 1e-9 else n)
        return np.array(out)

    def triangles(self):
        """-> V (n,3,3), UV (n,3,2), N (n,3,3), mat, layer, tint, tag per triangle; ears clipped where a face is concave"""
        FN = self.normals(); acc = {}
        for i, p in enumerate(self.P):
            if self.sm[i]:
                for v in p:
                    k = (self.sm[i],) + tuple(np.round(v * 32).astype(int)); acc[k] = acc.get(k, 0) + FN[i]
        V, T, NN, idx = [], [], [], []
        for i, p in enumerate(self.P):
            if self.sm[i]:
                n = np.array([acc[(self.sm[i],) + tuple(np.round(v * 32).astype(int))] for v in p]); l = np.linalg.norm(n, axis=1, keepdims=True); l[l < 1e-9] = 1; n = n / l
            else: n = np.repeat(FN[i][None], len(p), 0)
            for a, b, c in ears(p, FN[i]):
                V.append(p[[a, b, c]]); T.append(self.UV[i][[a, b, c]]); NN.append(n[[a, b, c]]); idx.append(i)
        return np.array(V), np.array(T), np.array(NN), np.array(idx, int)


def ears(p, n):
    m = len(p)
    if m == 3: return [(0, 1, 2)]
    if m == 4:
        # the diagonal that keeps both halves facing the normal, shorter one first
        for q in sorted((((0, 1, 2), (0, 2, 3)), ((1, 2, 3), (1, 3, 0))), key=lambda q: np.linalg.norm(p[q[0][0]] - p[q[0][2]])):
            if all(np.dot(np.cross(p[b] - p[a], p[c] - p[a]), n) > -1e-9 for a, b, c in q): return list(q)
    u = p[1] - p[0]; u = u / np.linalg.norm(u); v = np.cross(n, u); q = np.stack([p @ u, p @ v], 1)
    idx = list(range(m)); out = []
    cr = lambda a, b, c: (q[b][0] - q[a][0]) * (q[c][1] - q[a][1]) - (q[b][1] - q[a][1]) * (q[c][0] - q[a][0])
    while len(idx) > 3:
        best = None
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]; s = cr(a, b, c)
            if s <= 1e-9: continue
            if any(cr(a, b, o) >= -1e-9 and cr(b, c, o) >= -1e-9 and cr(c, a, o) >= -1e-9 and not (np.allclose(q[o], q[a]) or np.allclose(q[o], q[c]) or np.allclose(q[o], q[b])) for o in idx if o not in (a, b, c)): continue
            L = max(np.linalg.norm(q[a] - q[b]), np.linalg.norm(q[b] - q[c]), np.linalg.norm(q[a] - q[c])); g = s / (L * L)
            if best is None or g > best[0]: best = (g, k)
        if best is None: idx.pop(1); continue
        k = best[1]; out.append((idx[k - 1], idx[k], idx[(k + 1) % len(idx)])); idx.pop(k)
    a, b, c = idx
    if cr(a, b, c) > 1e-9: out.append((a, b, c))
    return out
