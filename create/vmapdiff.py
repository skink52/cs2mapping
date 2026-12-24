"""Is it the same map? A hash of everything in a binary .vmap except the random element GUIDs, a node-by-node comparison of two, or a sorted text
dump that shows what moved, changed, came and went. For whoever changes a map generator and wants to know what that did, or that it did nothing.

usage: python vmapdiff.py <a.vmap>            prints the hash, the element count and the size
       python vmapdiff.py <a.vmap> <b.vmap>   compares element by element (type, name, every attribute, references by position);
                                              exit 0 = the same, 1 = lists the first differences
       --ids: also the referenceIDs and the meshes' random seeds, for a generator that draws them from a seeded stream (not after
              tools/probefix.py, which draws its own)
       python vmapdiff.py --dump <a.vmap> <out.txt[.gz]>    one line per map node (entity or mesh, with everything under it), sorted
       python vmapdiff.py --compare-dump <a.txt> <b.txt> [--list N]    what differs, by model; exit 1 when something does
       python vmapdiff.py --selftest
Not to be confused with tools/mapdigest.py, a readable list of entities and their I/O without geometry, and tools/vmapmerge.py, which merges.

A dump line, tab separated: kind, class or materials, targetname, model, position (a mesh: the middle of its box), angles, scales, vertices and
faces, box size, entity keys, a hash of the texts and whole numbers followed by the averages of each number array (positions, uv, normals,
paint), a hash of everything. Node ids, referenceIDs and random seeds are left out. The last hash can differ between Windows and Linux in
the last bit of a sine: such a pair is compared by the readable values within a tolerance and counts as the same.
The comparison by position (a.vmap b.vmap) is strict: one node more in the middle and everything after it differs. Then compare dumps.

Two uses: a faster generator must write the same map (generate with old and new, compare). And a generator that keeps hand edits must keep none
when nobody edited: generate a map from its own output; it must be identical, and the keeper must report 0 kept pieces.
vmaplib gives most elements a random GUID (uuid4), so two runs never match byte for byte; stable GUIDs (keyed nodes) are compared.
Memory: the hash and the comparison read each file whole (and one element at a time); a dump holds every element, about 2.5 times the file (measured: 390 MB map, 918 MB, 23 s).

How far checked: Unit tested (--selftest), and used on generated maps of 120,000 elements. AI-generated code for skink52's cs2mapping.
Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import collections, gzip, hashlib, math, os, struct, sys
SIZE = {2: 4, 3: 4, 4: 1, 7: 4, 8: 4, 9: 8, 10: 12, 11: 16, 12: 12, 13: 16, 14: 64, 15: 8, 16: 1}
i32 = struct.Struct('<i').unpack_from


def elements(path, ids=False):
    """yields (type, name, stable guid or None, [(attribute, type, raw value)]) in file order; string values as bytes. A node with a key
    has a referenceID cut from its GUID (vmaplib.stable_id): both are kept. Any other GUID is random and left out; its referenceID comes
    from the generator's stream, as the meshes' randomSeed does: kept with ids=True"""
    d = open(path, 'rb').read(); p = d.index(b'\n') + 2
    def cstr():
        nonlocal p
        e = d.index(b'\0', p); v = d[p:e]; p = e + 1; return v
    def i():
        nonlocal p
        v = i32(d, p)[0]; p += 4; return v
    def value(t, tab):
        nonlocal p
        if t > 32:
            n = i(); b = t - 32
            if b == 5: return tuple(cstr() for _ in range(n))
            if b == 1: return tuple(i() for _ in range(n))
            if b == 6: return tuple(value(6, tab) for _ in range(n))
            s = d[p:p + n * SIZE[b]]; p += n * SIZE[b]; return s
        if t == 5: return tab[i()] if tab is not None else cstr()
        if t == 1: return i()
        if t == 6:
            n = i(); s = d[p:p + n]; p += n; return s
        s = d[p:p + SIZE[t]]; p += SIZE[t]; return s
    for _ in range(i()):
        for _ in range(i()): cstr(); p += 1; value(d[p - 1], None)
    tab = [cstr() for _ in range(i())]; heads = []
    for _ in range(i()):
        t, n = tab[i()], tab[i()]; g = d[p:p + 16]; p += 16
        heads.append((t, n, g))
    for t, n, g in heads:
        at = []
        for _ in range(i()):
            k = tab[i()]; ty = d[p]; p += 1; at.append((k, ty, value(ty, tab)))
        want = struct.pack('<Q', (int.from_bytes(g, 'big') >> 65) or 1); keyed = any(k == b'referenceID' and v == want for k, _, v in at)
        if not keyed:
            g = None
            if not ids: at = [q for q in at if q[0] != b'referenceID']
        if not ids: at = [q for q in at if q[0] != b'randomSeed']                    # vmaplib draws a mesh's seed anew in every run
        yield t, n, g, at
    if p != len(d): raise ValueError('trailing bytes in %s' % path)


def digest(path, ids=False):
    h = hashlib.sha256(); n = 0
    for t, nm, g, at in elements(path, ids):
        n += 1; h.update(repr((t, nm, g, len(at))).encode())
        for k, ty, v in at:
            h.update(k + bytes((ty,))); h.update(v if isinstance(v, bytes) else repr(v).encode()); h.update(b'|')
    return h.hexdigest(), n


def compare(a, b, show=12, ids=False):
    from itertools import zip_longest
    bad = 0; n = 0
    for x, y in zip_longest(elements(a, ids), elements(b, ids)):
        n += 1
        if x == y: continue
        bad += 1
        if bad > show: continue
        if x is None or y is None: print('  element %d only in %s' % (n - 1, b if x is None else a)); continue
        if x[:3] != y[:3]: print('  element %d: %s | %s' % (n - 1, x[:3], y[:3])); continue
        for p, q in zip_longest(x[3], y[3]):
            if p != q: print('  element %d %s %s: %s | %s' % (n - 1, x[0].decode(), x[1].decode(), repr(p)[:160], repr(q)[:160])); break
    print('%d elements, %d differ' % (n, bad)); return bad


# ---------------------------------------------------------------- one line per node, for two machines
NOT = (b'nodeID', b'referenceID', b'randomSeed')
FLOATS = {3: 1, 9: 2, 10: 3, 11: 4, 12: 3, 13: 4}         # attribute type -> numbers per value
KIND, CLS, NAME, MODEL, POS, ANG, SCALE, COUNT, SIZE_, KEYS, SOFT, EXACT = range(12)


def nodes(path):
    """-> the dump's lines (lists of the 12 fields), sorted"""
    import numpy as np
    E = list(elements(path)); at = [{k: (ty, v) for k, ty, v in e[3]} for e in E]; out = []
    def floats(v): return np.frombuffer(v, '<f4')
    def num(v, d=2): return ' '.join('%.*f' % (d, x + 0.0) for x in np.round(np.asarray(v, float), d) + 0.0)
    def walk(i, soft, exact, mean, skip=()):
        """hash an element and what hangs under it, child nodes left out (they have lines of their own)"""
        for k, ty, v in E[i][3]:
            if k in NOT or k in skip: continue
            exact.update(k)
            for j in ((v,) if ty == 1 else v if ty == 33 else ()):
                if j >= 0: walk(j, soft, exact, mean)
            if ty in (1, 33): continue
            b = v if isinstance(v, bytes) else repr(v).encode(); exact.update(b); t = ty - 32 if ty > 32 else ty
            if t in FLOATS:
                if len(b): q = floats(b).astype(float).reshape(-1, FLOATS[t]); mean += q.mean(0).tolist() + [float(q.std())]
                continue
            soft.update(k); soft.update(b)
    where = {i for i, e in enumerate(E) if e[0] == b'CDmePolygonMeshDataStream' and e[1].startswith(b'position')}
    for i, (t, _, _, _) in enumerate(E):
        a = at[i]
        if t not in (b'CMapEntity', b'CMapMesh'): continue
        soft, exact, mean = hashlib.sha256(), hashlib.sha256(), []; o = floats(a[b'origin'][1]); r = [''] * 12; r[KIND] = t.decode()[4:]
        r[ANG] = num(floats(a[b'angles'][1])); r[SCALE] = num(floats(a[b'scales'][1]), 3)
        if t == b'CMapEntity':
            kv = {k.decode(): v[1].decode('utf-8', 'replace') if isinstance(v[1], bytes) and v[0] == 5 else repr(v[1]) for k, v in at[a[b'entity_properties'][1]].items()}
            r[CLS], r[NAME], r[MODEL] = kv.pop('classname', ''), kv.pop('targetname', ''), kv.pop('model', '')
            r[POS] = num(o); r[KEYS] = ';'.join('%s=%s' % (k, kv[k].replace('\t', ' ').replace('\n', ' ')) for k in sorted(kv))
            walk(i, soft, exact, mean, (b'children', b'entity_properties', b'origin', b'angles', b'scales'))
        else:
            m = at[a[b'meshData'][1]]; r[CLS] = ' '.join(sorted(x.decode() for x in m[b'materials'][1]))
            P = next(floats(at[j][b'data'][1]).reshape(-1, 3) for j in at[m[b'vertexData'][1]][b'streams'][1] if j in where)
            lo, hi = (P.min(0) + o, P.max(0) + o) if len(P) else (o, o)
            r[POS] = num((lo + hi) / 2, 1); r[SIZE_] = num(hi - lo, 1); r[COUNT] = '%d/%d' % (len(P), len(m[b'faceEdgeIndices'][1]) // 4)
            walk(i, soft, exact, mean, (b'children', b'origin', b'angles', b'scales'))
        exact.update(repr(r).encode()); r[SOFT] = ' '.join([soft.hexdigest()[:8]] + ['%.3f' % (v + 0.0) for v in mean]); r[EXACT] = exact.hexdigest()[:10]; out.append(r)
    return sorted(out)


def _open(p, m): return gzip.open(p, m + 't', encoding='utf-8', newline='\n') if p.endswith('.gz') else open(p, m, encoding='utf-8', newline='\n')


def dump(vmap, out):
    n = nodes(vmap)
    with _open(out, 'w') as f: f.writelines('\t'.join(r) + '\n' for r in n)
    print('%s: %d nodes' % (out, len(n))); return n


def read_dump(p):
    with _open(p, 'r') as f: return [l.rstrip('\n').split('\t') for l in f]


def label(r):
    """what a node is, for a table: the model's name, else the class, else the mesh's first material"""
    if r[MODEL]: return r[CLS] + ' ' + r[MODEL].split('/')[-1].replace('.vmdl', '')
    return r[CLS] if r[KIND] == 'Entity' else 'mesh ' + ' + '.join(x.split('/')[-1].replace('.vmat', '') for x in r[CLS].split(' ')[:2])


def differences(A, B, near=96.0):
    """-> dict(same, close (only last-bit differences), changed [(a, b, [what])], gone [a], new [b])"""
    cb = collections.Counter(r[EXACT] for r in B); ca = collections.Counter(r[EXACT] for r in A); both = ca & cb
    def rest(R):
        k = collections.Counter(both); o = []
        for r in R:
            if k[r[EXACT]] > 0: k[r[EXACT]] -= 1
            else: o.append(r)
        return o
    a, b = rest(A), rest(B); d = dict(same=len(A) - len(a), close=0, changed=[], gone=[], new=[]); xyz = lambda r: [float(v) for v in r[POS].split()]
    ga, gb = collections.defaultdict(list), collections.defaultdict(list)
    for R, g in ((a, ga), (b, gb)):
        for r in R: g[(r[KIND], r[CLS], r[MODEL])].append((xyz(r), r))
    for k in sorted(set(ga) | set(gb)):
        L, R = ga[k], gb[k]; pr = sorted((math.dist(p, q), i, j) for i, (p, _) in enumerate(L) for j, (q, _) in enumerate(R)
                                         if abs(p[0] - q[0]) <= near and abs(p[1] - q[1]) <= near and math.dist(p, q) <= near)
        ui, uj = set(), set()
        for s_, i, j in pr:
            if i in ui or j in uj: continue
            ui.add(i); uj.add(j); x, y = L[i][1], R[j][1]; what = []
            if s_ > 0.25: what.append('moved %.1f u' % s_)
            for f, w in ((NAME, 'name'), (COUNT, 'faces')):
                if x[f] != y[f]: what.append('%s %s -> %s' % (w, x[f] or '-', y[f] or '-'))
            for f, w, tol in ((ANG, 'turned', 0.021), (SCALE, 'scaled', 0.0021), (SIZE_, 'size', 0.21)):
                u, v = ([float(c) for c in z[f].split()] for z in (x, y))
                if any(abs(c - e) > tol for c, e in zip(u, v)): what.append('%s %s -> %s' % (w, x[f], y[f]))
            if x[KEYS] != y[KEYS]:
                u, v = (dict(q.split('=', 1) for q in z[KEYS].split(';') if '=' in q) for z in (x, y))
                what += ['%s %s -> %s' % (q, u.get(q, '-'), v.get(q, '-')) for q in sorted(set(u) | set(v)) if u.get(q) != v.get(q)]
            u, v = x[SOFT].split(' '), y[SOFT].split(' ')
            if not what and (len(u) != len(v) or u[0] != v[0] or any(abs(float(c) - float(e)) > 0.0051 for c, e in zip(u[1:], v[1:]))): what.append('paint, uv or shape')
            if what: d['changed'].append((x, y, what))
            else: d['close'] += 1
        d['gone'] += [r for i, (_, r) in enumerate(L) if i not in ui]; d['new'] += [r for j, (_, r) in enumerate(R) if j not in uj]
    return d


def report(d, n=25, names=('A', 'B')):
    """prints the differences by model -> how many nodes differ"""
    k = len(d['changed']) + len(d['gone']) + len(d['new'])
    print('%d nodes the same, %d more to the last bit; %d changed, %d only in %s, %d only in %s' % (d['same'], d['close'], len(d['changed']), len(d['gone']), names[0], len(d['new']), names[1]))
    T = collections.defaultdict(lambda: [0, 0, 0, collections.Counter()])
    for x, _, w in d['changed']: T[label(x)][0] += 1; T[label(x)][3].update(q.split(' ')[0] for q in w)
    for x in d['gone']: T[label(x)][1] += 1
    for x in d['new']: T[label(x)][2] += 1
    for q, (c, g, w, why) in sorted(T.items(), key=lambda t: (-sum(t[1][:3]), t[0]))[:n]:
        print('  %-58s changed %4d  gone %4d  new %4d  %s' % (q[:58], c, g, w, ', '.join('%s %d' % v for v in why.most_common(4))))
    if len(T) > n: print('  ... %d more kinds' % (len(T) - n))
    return k


def selftest():
    """writes small maps with vmaplib, changes them, and looks whether each change is seen"""
    import tempfile
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import vmapgen, vmaplib, primitives as P
    P.CATALOG = None; bad = 0; tpl = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'box_template.vmap')
    def check(name, ok):
        nonlocal bad
        print('%-4s %s' % ('ok' if ok else 'FAIL', name)); bad += not ok
    def make(p, x=0.0, h=64, extra=False, msg='hello'):
        m = vmapgen.open_map(tpl, os.path.dirname(p)); P.add(P.box((-256, -256, -16), (256, 256, 0)), 'g'); P.add(P.box((0, 0, 0), (64, 64, h)), 'g')
        vmaplib.ent('info_target', (x, 0, 8), group='g', targetname='spot', message=msg); vmaplib.ent('info_target', (100, 100, 8), group='g', targetname='other')
        if extra: vmaplib.ent('info_target', (-100, 0, 8), group='g', targetname='late')
        vmapgen.finish(m, p, group='g'); return p
    with tempfile.TemporaryDirectory() as d:
        f = lambda n: os.path.join(d, n); a, b = make(f('a.vmap')), make(f('b.vmap'))
        check('two runs: other bytes, the same hash', open(a, 'rb').read() != open(b, 'rb').read() and digest(a) == digest(b) and compare(a, b) == 0)
        for name, k in (('an entity moved', dict(x=1.0)), ('a mesh changed', dict(h=65)), ('a key changed', dict(msg='bye'))): c = make(f('c.vmap'), **k); check('%s: another hash, a difference' % name, digest(a)[0] != digest(c)[0] and compare(a, c, 2) > 0)
        dump(a, f('a.txt')); dump(b, f('b.txt.gz')); x = differences(read_dump(f('a.txt')), read_dump(f('b.txt.gz'))); check('dumps of the two runs: nothing changed', not report(x))
        dump(make(f('c.vmap'), x=20.0, h=70, extra=True), f('c.txt')); x = differences(read_dump(f('a.txt')), read_dump(f('c.txt'))); report(x); w = sorted((label(p[0]), p[2][0]) for p in x['changed'])
        check('one moved 20 u, one mesh changed, one new: %s' % w, len(x['changed']) == 2 and any('moved 20.0 u' in q[1] for q in w) and [r[NAME] for r in x['new']] == ['late'] and not x['gone'])
    print('%d failed' % bad); return 1 if bad else 0


if __name__ == '__main__':
    if '-h' in sys.argv or '--help' in sys.argv: print(__doc__); sys.exit(0)
    if '--selftest' in sys.argv: sys.exit(selftest())
    if '--dump' in sys.argv: q = [v for v in sys.argv[1:] if v != '--dump']; dump(q[0], q[1]); sys.exit(0)
    if '--compare-dump' in sys.argv:
        q = sys.argv[1:]; n_ = 0
        if '--list' in q: k_ = q.index('--list'); n_ = int(q[k_ + 1]); del q[k_:k_ + 2]
        q.remove('--compare-dump'); d_ = differences(read_dump(q[0]), read_dump(q[1])); bad = report(d_)
        for x_, y_, w_ in d_['changed'][:n_]: print('  changed %s at %s: %s' % (label(x_), x_[POS], '; '.join(w_)[:200]))
        for t_ in ('gone', 'new'):
            for x_ in d_[t_][:n_]: print('  %s %s %s at %s' % (t_, label(x_), x_[NAME], x_[POS]))
        sys.exit(1 if bad else 0)
    a = [v for v in sys.argv[1:] if v != '--ids']; ids = '--ids' in sys.argv
    if not a: print(__doc__); sys.exit(2)
    if len(a) > 1: sys.exit(1 if compare(a[0], a[1], ids=ids) else 0)
    h, n = digest(a[0], ids); print('%s  %d elements  %.1f MB  %s' % (h, n, os.path.getsize(a[0]) / 1e6, a[0]))
