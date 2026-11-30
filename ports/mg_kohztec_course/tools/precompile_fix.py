"""mg_kohztec_course: fourth round, before a full compile (AI-generated).

  python precompile_fix.py <vmap in> <vmap out> <io.js>      (after boulder_fix, names_fix, pool_fix)

- z-fighting, brush entities, water and same-material overlaps included (zfight.py leaves the last two alone):
  water faces that don't look up -> nodraw where they lie on a drawn face; flat wall faces wholly under a rebuilt displacement -> nodraw; of the
  rest, the see-through or smaller face moves 0.25 u out. Displacement meshes are never moved.
- 5 back-to-back aztec_stone_mantle pairs (0.33 u apart, tops and ends in one plane): the second one moves 0.4 u in y and z
- fall damage: CS:GO set filter_falldmg on everyone at the start arch; the same touch now also tells the io script (NoFall)
- 5 flat trigger pieces trigsplit left (a single face each, next to the full box) removed; voxel_size 32 (not a CS2 choice) -> 24
- the drop pool's func_water back at its CS:GO height (its old sheet goes with this compile)
"""
import collections, os, re, sys
TOOLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
sys.path.insert(0, TOOLS)
import vmapedit as V, dmx, zfight as Z

src, out, js_p = sys.argv[1:4]
CONTENT = r'C:\source1\links\content_addons\mg_kohztec_course'
m = V.Map(src)
pm = m.parent_of()
MESH = b'CMapMesh'
done = collections.Counter()
NUDGE, GAP, MINA = 0.25, 0.2, 16.0

# ---- drop pool back up
for e in m.by_class('func_water'):
    if [round(v) for v in m.origin(e)] == [-400, -1688, 71]:
        for n in m.children(e):
            a = dmx.geta(m.E[n], b'origin'); a[2] = type(a[2])([a[2][0], a[2][1], 71.5]); done['pool up'] += 1

# ---- flat trigger pieces, voxel sizes, mantles
for e in list(m.by_class('trigger_multiple')):
    p = [q for n in m.children(e) if m.type(n) == MESH for q in m.mesh_points(n)]
    if p and min(max(q[k] for q in p) - min(q[k] for q in p) for k in range(3)) < 0.6: done['flat triggers'] += int(m.remove_node(e))
for e in m.by_class('env_combined_light_probe_volume'):
    if m.P(e, 'voxel_size') in ('32', '32.0'): m.setp(e, 'voxel_size', '24.0'); done['voxel'] += 1
props = [e for e in m.by_class('prop_static') if str(m.P(e, 'model')).endswith('aztec_stone_mantle.vmdl')]
moved = set()
for a in props:
    for b in props:
        if a != b and a not in moved and b not in moved and max(abs(x - y) for x, y in zip(m.origin(a), m.origin(b))) < 1:
            t = a if abs(m.g(a, b'angles')[1]) > 90 else b
            o = m.origin(t); at = dmx.geta(m.E[t], b'origin'); at[2] = type(at[2])([o[0], o[1] + 0.4, o[2] + 0.4]); moved |= {a, b}; done['mantles'] += 1

# ---- z-fighting
owner, undrawn, dyn = Z.entity_info(m)
cache = {}
drawn = lambda mat: not cache.setdefault(mat, Z.transparent(mat, CONTENT))
water = lambda mat: 'water' in mat and 'waterfall' not in mat
def scan():
    F = []
    for n, f, mat, poly in Z.faces(m):
        if len(poly) < 3 or not drawn(mat) or owner(n) in undrawn: continue
        pl = Z.plane(poly)
        if pl: F.append((n, f, mat, poly, pl[0], pl[1]))
    b = collections.defaultdict(list)
    for k, x in enumerate(F): b[tuple(round(v, 1) for v in x[4]) + (int(x[5] // 8),)].append(k)
    pairs = []
    for key, L in b.items():
        M = L + b.get(key[:3] + (key[3] + 1,), [])
        for ii, i in enumerate(L):
            for j in M[ii + 1:]:
                A, B = F[i], F[j]
                if A[0] == B[0] or Z.dot(A[4], B[4]) < 0.9995 or abs(Z.dot(A[4], B[3][0]) - A[5]) > GAP: continue
                q1, q2 = Z.to2d(A[3], A[4]), Z.to2d(B[3], A[4])
                if any(min(p[k] for p in q1) >= max(p[k] for p in q2) or min(p[k] for p in q2) >= max(p[k] for p in q1) for k in (0, 1)): continue
                s = Z.clip(q1, q2)
                if len(s) >= 3 and abs(Z.area2(s)) >= MINA: pairs.append((A, B, abs(Z.area2(s)), abs(Z.area2(q1)), abs(Z.area2(q2))))
    return F, pairs

DISP = {n for n in range(len(m.E)) if m.type(n) == MESH and n in pm and m.type(pm[n]) != b'CMapEntity' and len(m.mesh_points(n)) > 60}
shifted = {}
def nudge(x):
    n, f, nr = x[0], x[1], x[4]
    if not Z.unrotated(m, n): return None
    el = m.E[m.g(n, b'meshData')]; get = lambda k: dmx.get(el, k)
    vdi, evi, eni, fei = get(b'vertexDataIndices'), get(b'edgeVertexIndices'), get(b'edgeNextIndices'), get(b'faceEdgeIndices')
    pos = next(dmx.get(m.E[st], b'data') for st in dmx.get(m.E[get(b'vertexData')], b'streams') if m.E[st]['name'].startswith(b'position'))
    e = e0 = fei[f]
    for _ in range(4096):
        k = vdi[evi[e]]; key = (n, k, rnd, tuple(round(v, 2) for v in nr))
        if key not in shifted:
            shifted[key] = 1; p = pos[k]; pos[k] = type(p)([p[t] + nr[t] * NUDGE for t in range(3)])
        e = eni[e]
        if e == e0: break
    return True

def covered(face, by_node, F):
    """Share of the face under the drawn faces of one mesh, seen along the face's normal, within 400 u."""
    q = Z.to2d(face[3], face[4]); tot = 0.0
    for x in F:
        if x[0] == by_node and Z.dot(x[4], face[4]) > 0.05 and abs(Z.dot(face[4], x[3][0]) - face[5]) < 400:
            s = Z.clip(Z.to2d(x[3], face[4]), q)
            if len(s) >= 3: tot += abs(Z.area2(s))
    return tot / max(abs(Z.area2(q)), 1e-6)

for rnd in range(4):
    F, pairs = scan(); print('round', rnd, 'overlapping face pairs', len(pairs), 'different materials', sum(a[2] != b[2] for a, b, *_ in pairs))
    gone, touched = set(), set()
    for A, B, ov, a1, a2 in pairs:
        ka, kb = (A[0], A[1]), (B[0], B[1])
        if ka in gone or kb in gone or ka in touched or kb in touched: continue
        w = [x for x in (A, B) if water(x[2]) and x[4][2] < 0.7]
        if w:
            for x in w:
                if len(w) == 1 or x is w[0]: Z.hide(m, x[0], x[1]); gone.add((x[0], x[1])); done['water faces hidden'] += 1
            continue
        da, db = A[0] in DISP, B[0] in DISP
        if da != db:
            flat, disp = (B, A) if da else (A, B)
            if flat[2] == disp[2] and covered(flat, disp[0], F) > 0.99: Z.hide(m, flat[0], flat[1]); gone.add((flat[0], flat[1])); done['backing hidden'] += 1
            elif nudge(flat): touched.add((flat[0], flat[1])); done['nudged'] += 1
            continue
        if da and db: done['displacement pairs left'] += rnd == 3; continue
        if ov >= 0.98 * min(a1, a2) and A[2] == B[2] and owner(A[0]) == owner(B[0]):
            x = A if a1 <= a2 else B; Z.hide(m, x[0], x[1]); gone.add((x[0], x[1])); done['duplicate hidden'] += 1; continue
        st = [x for x in (A, B) if Z.see_through(x[2], CONTENT)]
        x = st[0] if len(st) == 1 else (A if a1 <= a2 else B)
        if nudge(x): touched.add((x[0], x[1])); done['nudged'] += 1
        else: done['rotated, left'] += rnd == 3
    if not gone and not touched: break
F, pairs = scan()
left = collections.Counter(tuple(sorted((a[2].split('/')[-1], b[2].split('/')[-1]))) for a, b, *_ in pairs)
print('left', len(pairs), left.most_common(12))

# ---- fall damage immunity
n = 0
for e in m.by_class('trigger_multiple'):
    if any(m.conn_tuple(c)[2] == 'SetDamageFilter' for c in m.conns(e)): m.add_conn(e, 'OnStartTouch', 'mg_kohztec_course_io_script', 'RunScriptInput', 'NoFall'); n += 1
assert n == 1
m.save(out); print(dict(done))

js = open(js_p, encoding='utf-8').read()
assert 'NoFall' not in js
a = re.search(r'    const o = player\.GetAbsOrigin\(\), p = \[o\.x, o\.y, o\.z\];\n    if \(SOFT_LANDINGS', js)
assert a
js = js[:a.start()] + '    if (noFall.has(slotOf(player))) return { abort: true };\n' + js[a.start():]
js = js.replace('const SOFT_LANDINGS = [', '''// CS:GO set filter_falldmg (no fall damage) on everyone who walked through the start arch, until they died; NoFall is that touch.
// SOFT_LANDINGS covers players who got past the arch another way (noclip, a late spawn).
/** @type {Set<number>} */
const noFall = new Set();   // player slots
Instance.OnScriptInput("NoFall", ({ activator }) => { const s = activator instanceof CSPlayerPawn ? slotOf(activator) : -1; if (s >= 0) noFall.add(s); });
const SOFT_LANDINGS = [''')
assert js.count('Instance.OnPlayerReset(({ player }) => {\n') == 1 and 'function slotOf' in js
js = js.replace('Instance.OnPlayerReset(({ player }) => {\n', 'Instance.OnPlayerReset(({ player }) => {\n    noFall.delete(slotOf(player));\n')
open(js_p, 'w', encoding='utf-8', newline='\n').write(js)
