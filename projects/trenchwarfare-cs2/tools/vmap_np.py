"""Small-memory reader and in-place writer of a .vmap (binary DMX 9): only what a paint stage needs. The file stays one block of bytes; number arrays are numpy views on it, so a stage that
only rewrites paint or swaps a material name leaves every other byte as it is (Vmap.save returns what it wrote, Vmap.same proves it). About 0.6 GB and 20 s for the 142 MB map; vmapedit
(every element as Python objects) needs over 3 GB. Reading and byte edits only: no elements are added or removed. AI-generated (Claude) for skink52."""
import struct
import numpy as np
SIZE = {2: 4, 3: 4, 4: 1, 7: 4, 8: 4, 9: 8, 10: 12, 11: 16, 12: 12, 13: 16, 14: 64, 15: 8, 16: 1, 1: 4}
NUM = {2: ('<i4', 1), 3: ('<f4', 1), 4: ('u1', 1), 7: ('<i4', 1), 8: ('u1', 4), 9: ('<f4', 2), 10: ('<f4', 3), 11: ('<f4', 4), 12: ('<f4', 3), 13: ('<f4', 4), 15: ('<u8', 1), 1: ('<i4', 1), 14: ('<f4', 16), 16: ('u1', 1)}


class Vmap:
    def __init__(s, path):
        s.path = path; s.b = bytearray(open(path, 'rb').read()); b = s.b; s.edits = []; u = struct.Struct('<i').unpack_from; i = b.index(b'\n') + 2; assert b[i - 1] == 0
        n = u(b, i)[0]; i += 4; s.prefix = {}
        for _ in range(n):
            k = u(b, i)[0]; i += 4
            for _ in range(k):
                j = b.index(0, i); nm = bytes(b[i:j]); t = b[j + 1]; s.prefix[nm] = (t, j + 2); i = s._skip(j + 2, t, True)
        n = u(b, i)[0]; i += 4; st = []
        for _ in range(n): j = b.index(0, i); st.append(bytes(b[i:j])); i = j + 1
        s.st = st; n = u(b, i)[0]; i += 4; h = np.frombuffer(bytes(b[i:i + 24 * n]), np.dtype([('t', '<i4'), ('n', '<i4'), ('g', 'V16')])); s.et = h['t'].copy(); s.en = h['n'].copy(); i += 24 * n; at = np.empty(n, np.int64)
        for e in range(n):
            at[e] = i; k = u(b, i)[0]; i += 4
            for _ in range(k):
                t = b[i + 4]; i += 5
                if t > 32:
                    c = u(b, i)[0]; i += 4; q = t - 32
                    if q == 5:
                        for _ in range(c): i = b.index(0, i) + 1
                    elif q == 6:
                        for _ in range(c): i += 4 + u(b, i)[0]
                    else: i += c * SIZE[q]
                elif t == 5: i += 4
                elif t == 6: i += 4 + u(b, i)[0]
                else: i += SIZE[t]
        assert i == len(b), 'not a DMX 9 file: %d of %d bytes read' % (i, len(b)); s.at = at; s.idx = {v: k for k, v in enumerate(st)}

    def _skip(s, i, t, inline):
        b = s.b; u = struct.Struct('<i').unpack_from
        if t > 32:
            c = u(b, i)[0]; i += 4
            for _ in range(c): i = s._skip(i, t - 32, True)
            return i
        if t == 5: return b.index(0, i) + 1 if inline else i + 4
        return i + 4 + u(b, i)[0] if t == 6 else i + SIZE[t]

    def attrs(s, e):
        """{name: (type, offset of the value)}"""
        b = s.b; u = struct.Struct('<i').unpack_from; i = int(s.at[e]); k = u(b, i)[0]; i += 4; r = {}
        for _ in range(k): t = b[i + 4]; r[s.st[u(b, i)[0]]] = (t, i + 5); i = s._skip(i + 5, t, False)
        return r
    def val(s, r, k, d=None):
        """a value: number(s) as numpy view (arrays) / python (scalars), strings as bytes"""
        if k not in r: return d
        t, i = r[k]; b = s.b; u = struct.Struct('<i').unpack_from
        if t > 32:
            c = u(b, i)[0]; i += 4; q = t - 32
            if q == 5:
                o = []
                for _ in range(c): j = b.index(0, i); o.append(bytes(b[i:j])); i = j + 1
                return o
            f, w = NUM[q]; a = np.frombuffer(b, f, c * w, i); return a.reshape(c, w) if w > 1 else a
        if t == 5: return s.st[u(b, i)[0]]
        f, w = NUM[t]; a = np.frombuffer(b, f, w, i); return a.tolist() if w > 1 else a[0].item()
    def type(s, e): return s.st[s.et[e]]
    def of(s, *names):
        w = [s.idx[n] for n in names if n in s.idx]; return np.nonzero(np.isin(s.et, w))[0].tolist()
    def parents(s):
        """child node -> parent node (children arrays)"""
        p = {}
        for e in s.of(b'CMapWorld', b'CMapEntity', b'CMapGroup', b'CMapMesh', b'CMapPrefab', b'CMapInstance'):
            for c in (s.val(s.attrs(e), b'children', []) if True else []): p[int(c)] = e
        return p
    def props(s, e):
        r = s.attrs(e); p = s.val(r, b'entity_properties', -1); q = s.attrs(p) if p >= 0 else {}; return {k.decode(): s.st[struct.unpack_from('<i', s.b, v[1])[0]].decode('utf-8', 'replace') for k, v in q.items() if v[0] == 5}

    def mesh(s, n):
        """arrays of a CMapMesh: P (world), corners sorted by face (vertex, face-vertex index), materials, streams as {name: (view (k,w), type)}"""
        r = s.attrs(n); md = s.val(r, b'meshData', -1)
        if md < 0: return None
        a = s.attrs(md); g = lambda k: s.val(a, k); fst = {}
        def sts(k):
            o = {}
            for e in s.val(s.attrs(g(k)), b'streams', []): q = s.attrs(int(e)); o[s.st[s.en[e]].decode().split(':')[0] + ':' + s.st[s.en[e]].decode().split(':')[-1]] = s.val(q, b'data')
            return o
        vs, fv, fd = sts(b'vertexData'), sts(b'faceVertexData'), sts(b'faceData'); ev, nx, ef, evd, vdi = (g(k) for k in (b'edgeVertexIndices', b'edgeNextIndices', b'edgeFaceIndices', b'edgeVertexDataIndices', b'vertexDataIndices'))
        o = np.array(s.val(r, b'origin', [0, 0, 0]), float); an = s.val(r, b'angles', [0, 0, 0]); sc = np.array(s.val(r, b'scales', [1, 1, 1]), float); P = vs['position:0'].astype(float) * sc
        if any(an): from scipy.spatial.transform import Rotation as R; P = P @ R.from_euler('ZYX', [an[1], an[0], an[2]], degrees=True).as_matrix().T
        return dict(n=n, md=md, r=r, a=a, P=P + o, o=o, ang=an, sc=sc, mats=[x.decode() for x in g(b'materials') or []], vs=vs, fv=fv, fd=fd, ev=ev, nx=nx, ef=ef, evd=evd, v=vdi[ev], fe=g(b'faceEdgeIndices'), fdi=g(b'faceDataIndices'), vg=(s.val(r, b'customVisGroup', b'') or b'').decode(), phys=(s.val(r, b'physicsType', b'') or b'').decode())
    @staticmethod
    def tris(q):
        """(vertex ids (k,3), face-vertex ids (k,3), face (k)) as fans from each face's first corner"""
        h0 = q['fe'].astype(np.int64); nx = q['nx']; a = h0; b = nx[a]; c = nx[b]; T, D, F = [], [], []; f = np.arange(len(h0)); k = c != h0
        for _ in range(4096):
            a, b, c, f, h0 = a[k], b[k], c[k], f[k], h0[k]
            if not len(f): break
            T.append(np.stack([q['v'][a], q['v'][b], q['v'][c]], 1)); D.append(np.stack([q['evd'][a], q['evd'][b], q['evd'][c]], 1)); F.append(f); b, c = c, nx[c]; k = c != h0
        return (np.concatenate(T), np.concatenate(D), np.concatenate(F)) if T else (np.zeros((0, 3), int),) * 2 + (np.zeros(0, int),)

    # ---------------------------------------------------------------- writing
    def put(s, view, new):
        """overwrite a number array in place (same shape)"""
        new = np.asarray(new); assert new.shape == view.shape and np.isfinite(new.astype(float)).all(); view[...] = new; s.touched = getattr(s, 'touched', 0) + view.nbytes
        i = view.__array_interface__['data'][0] - np.frombuffer(s.b, 'u1').__array_interface__['data'][0]; s.edits.append((i, view.nbytes, None))
    def strings(s, r, k, new):
        """replace an inline string array (bytes list), length free; written by save()"""
        t, i = r[k]; assert t == 37; j = s._skip(i, t, True); s.edits.append((i, j - i, struct.pack('<i', len(new)) + b''.join(x + b'\0' for x in new)))
    def save(s, out):
        """bytes written; everything between the declared edits is copied as read"""
        i = 0; n = 0
        with open(out, 'wb') as f:
            for o, k, new in sorted(x for x in s.edits if x[2] is not None): n += f.write(memoryview(s.b)[i:o]); n += f.write(new); i = o + k
            n += f.write(memoryview(s.b)[i:])
        return n
    def same(s, src, out):
        """re-reads both files: True when every byte outside the declared edits is the input's"""
        a = np.fromfile(src, 'u1'); b = np.fromfile(out, 'u1'); i = j = 0; ok = True
        for o, k, new in sorted(s.edits, key=lambda x: x[0]): ok &= o >= i and np.array_equal(a[i:o], b[j:j + o - i]); j += o - i + (k if new is None else len(new)); i = o + k
        return ok and np.array_equal(a[i:], b[j:])
