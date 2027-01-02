"""check.py: measures what build.py made. python check.py   exit code 1 when something fails. About 45 s. With --write it puts its numbers into README.md; without, it says where README differs. AI-generated (Claude) for skink52."""
import json, math, os, re, sys
import numpy as np, cv2
from scipy import ndimage as ndi
from gtex import *
import table as TB, place as PL, vmats, edges
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, 'out', 'addon', vmats.REL); bad = []; n_ok = 0; rows = {}
def ok(c, text):
    global n_ok
    if c: n_ok += 1
    else: bad.append(text); print('  FAIL', text)
img = lambda n, k, f=cv2.IMREAD_UNCHANGED: cv2.imread('%s/cf_%s_%s.png' % (TEX, n, k), f)
dE = lambda a, b: float(np.linalg.norm(lab(a) - lab(b)))
LAY = json.load(open(os.path.join(HERE, 'out', 'layers.json'))); COAT = dict(west='#6a6b4c', east='#86765a'); hx = lambda c: '#%02x%02x%02x' % tuple(int(v * 255 + .5) for v in SRGB(np.clip(c, 0, 1)))
DES = open(os.path.join(HERE, '..', '..', 'docs', 'DESIGN.md'), encoding='utf-8').read(); ROW = {}
for k, cell in re.findall(r'(?m)^\| (Sett|Slab road|Asphalt|Grass / earth|Ballast) \| ([^|]*)\|', DES): c_ = re.findall(r'#[0-9A-Fa-f]{6}', re.sub(r'\(was[^)]*\)', '', cell)); ROW.update(zip(k.split(' / '), [q.lower() for q in c_]))
ok(len(ROW) == 6, 'DESIGN section 12 not understood: %s' % ROW); DESIGN = {n: ROW[r] for r, l in {'Sett': 'sett sett_worn sett_small fan fan_salt gutter yard', 'Slab road': 'slab slab_broken', 'Asphalt': 'asphalt asphalt_old', 'Grass': 'meadow meadow_long', 'earth': 'earth mud silt plough', 'Ballast': 'ballast ballast_oil cinders'}.items() for n in l.split()}; MEAS = {}

print('1 layers: colour from the written pictures against DESIGN section 12 (limit 3), distance to both coats (limit 10)\n%-13s %-8s %-8s %5s | %5s %5s | %5s %6s %6s' % ('layer', 'wanted', 'got', 'dLab', 'west', 'east', 'rough', 'slope', 'seam')); small = {}
for n in TB.LAYER:
    c, nr, r, h, a = img(n, 'color'), img(n, 'normal'), img(n, 'rough'), img(n, 'height'), img(n, 'ao'); N = c.shape[0]; ok(c.shape == nr.shape == (N, N, 3) and r.shape == h.shape == a.shape == (N, N) and N & (N - 1) == 0, n + ': sizes'); L = LIN(c[..., ::-1] / 255.); m = L.reshape(-1, 3).mean(0); want = DESIGN.get(n, LAY[n]['target']); d = dE(m, C(want))
    v = nr[..., ::-1].astype(F) / 127.5 - 1; ln = np.linalg.norm(v, axis=-1); ok(abs(ln - 1).max() < .02 and v[..., 2].min() > 0, n + ': normals'); slope = np.degrees(np.arccos(np.clip(v[..., 2] / ln, -1, 1))).mean(); ok(np.abs(v[..., :2].mean((0, 1))).max() < .05, n + ': normal map leans')
    w = [dE(m, C(q)) for q in COAT.values()]; s = max(0 if n == 'kerb' else np.abs(L[0] - L[-1]).mean() / np.abs(L[1:] - L[:-1]).mean(), np.abs(L[:, 0] - L[:, -1]).mean() / np.abs(L[:, 1:] - L[:, :-1]).mean()); ok(s < 1.6, '%s: seam %.2f' % (n, s)); ok(d < 3, '%s: colour %.1f' % (n, d)); ok(min(w) >= 10, '%s: coat contrast %.1f' % (n, min(w))) ; ok(np.percentile(L, 99.5) < .80, n + ': too white'); ok(r.min() > 60, n + ': mirror gloss in the dry picture')
    dx, dy = np.roll(h, 1, 1).astype(F) - np.roll(h, -1, 1), np.roll(h, -1, 0).astype(F) - np.roll(h, 1, 0); cx, cy = np.corrcoef(dx.ravel()[::7], v[..., 0].ravel()[::7])[0, 1], np.corrcoef(dy.ravel()[::7], v[..., 1].ravel()[::7])[0, 1]; ok(min(cx, cy) > .3, '%s: normal and height do not belong together (%.2f %.2f), or green points down' % (n, cx, cy))
    ok(.5 < a.mean() / 255 < 1 and a.std() / 255 > .01, n + ': AO'); ok(abs(r.mean() / 255 - LAY[n]['rough']) < .02, n + ': roughness'); ok(h.std() / 255 > .02, n + ': flat height'); MEAS[n] = (want, hx(m), d, r.mean() / 255)
    print('%-13s %-8s %-8s %5.2f | %5.1f %5.1f | %5.2f %5.0f° %6.2f%s' % (n, want, hx(m), d, *w, r.mean() / 255, slope, s, '' if n in DESIGN else '   own colour, no row in section 12')); f = N // int(LAY[n]['unit']); u = int(LAY[n]['unit']); small[n] = (cv2.resize(L, (u, u), interpolation=cv2.INTER_AREA), cv2.resize(h / F(255), (u, u), interpolation=cv2.INTER_AREA))

print('\n2 materials as painted on the map: mean colour dry / wet, and the repeat seen from the air: spots over about 12 u that come back with every picture, against those that do not (both as spread in Lab L; limit 0.7; without the joints of the slabs, which are meant to repeat; kerb and gutter are strips, no fields)\n%-15s %-8s %5s %-8s %7s %7s' % ('material', 'dry', 'dLab', 'wet', 'repeat', 'free')); mac = cv2.imread(TEX + '/cf_ground_macro.png')[..., ::-1] / F(255); PAINT = dict(cf_g_fan=(.15, .15), cf_g_sett=(.40, .12), cf_g_asphalt=(.42, .08), cf_g_slab=(0, .10), cf_g_slab_e=(0, .16), cf_g_base=(.45, .10), cf_g_yard=(.92, .18), cf_g_field=(.45, .03), cf_g_dirt=(.85, .12), cf_g_mud=(.7, .0), cf_g_plough=(1, 0), cf_g_ballast=(.35, .12), cf_g_gravel=(.26, .1), cf_g_salt=(.42, .1), cf_g_bed=(.2, .05), cf_g_sett_patch=(.05, .08), cf_g_kerb=(0, 0), cf_g_stone=(0, .1), cf_g_gutter=(0, .2), cf_g_alley=(0, .15))
Y, X = np.mgrid[0:1536, 0:1536].astype(F); t = T(1536, 1536, 'chk'); nx, ny = t.noise('x', 120, 700), t.noise('y', 100, 500)
def look(a, u, sc, ro): c, s = math.cos(math.radians(ro)), math.sin(math.radians(ro)); return cv2.remap(a, ((X * c - Y * s) * sc) % u, ((X * s + Y * c) * sc) % u, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
def slabbed(a, key):
    """whole slabs, each turned by the rule of place.py and tinted"""
    o = np.empty((1800, 1800) + a.shape[2:], F)  # the turned slabs
    for i in range(6):
        for j in range(6): k = PL.slab_turn(i, j); q = a[:, ::-1] if k & 4 else a; q = np.rot90(q, k & 3); o[j * 300:j * 300 + 300, i * 300:i * 300 + 300] = q * (np.array(PL.slab_tint(i, j), F) if a.ndim == 3 else 1)
    return o[:1536, :1536]
for k, M in TB.MAT.items():
    A = None
    for i, n in enumerate(M['layers']):
        if not n: continue
        u = TB.LAYER[n][1]; sc, ro = M.get('xf', {}).get(i, (1, 0)); c, h = (slabbed(q, k) if n.startswith('slab') else look(q, u, sc, ro) for q in small[n])
        if A is None: A = [c, h]; continue
        base = PAINT[k][i - 1]; w = np.kron(np.array([[PL.slab_broken(p_, q_) for p_ in range(6)] for q_ in range(6)], F), np.ones((300, 300), F))[:1536, :1536] if i == 1 and k.startswith('cf_g_slab') else sat(base + (.30 * (nx if i == 1 else ny) if 0 < base < 1 else 0)); c = c * TB.bright(M, i); so = TB.soft(M, i); f = ss(.5 - so, .5 + so, w + (h - A[1]) * 2.4 * w * (1 - w)); A = [mix(A[0], c, f), A[1] + (h - A[1]) * f]
    m0 = A[0].reshape(-1, 3).mean(0); c = A[0] * 2 * cv2.remap(mac, (X + .4 * Y) / 4, (Y - .4 * X) / 4, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); Ls = lab(c)[..., 0].astype(F); Ls = ndi.gaussian_filter(Ls, 5) - ndi.gaussian_filter(Ls, 90); u = 300 if M['layers'][0].startswith('slab') else TB.LAYER[M['layers'][0]][1]; n = 1536 // u; field = k not in ('cf_g_kerb', 'cf_g_gutter'); fold = Ls[:n * u, :n * u].reshape(n, u, n, u).mean((0, 2)); jm = slice(24, -24) if u == 300 else slice(None); fold = fold[jm, jm]; once = (Ls.std() ** 2 - fold.std() ** 2) ** .5; peak = float(max(fold.std() ** 2 - once ** 2 / n ** 2, 0) ** .5)
    tgt = DESIGN.get(M['layers'][0] if PAINT[k][0] < .6 else (M['layers'][1] or M['layers'][0]));  d = dE(m0, C(tgt)) if tgt and k not in ('cf_g_salt', 'cf_g_base') else 0; ok(min(dE(m0, C(q)) for q in COAT.values()) >= 10, '%s: painted, too near a coat' % k); ok(d < 3, '%s: painted colour %.1f' % (k, d)); ok(not field or peak < .7, '%s: visible repeat %.2f' % (k, peak)); rows[k] = (hx(m0), round(d, 1), round(peak, 2), round(float(once), 2)); print('%-15s %-8s %5s %-8s %7.2f %7.2f' % (k, hx(m0), '%.1f' % d if tgt and d else 'mix', hx(m0 * (1 - TB.WET['strength'] * (1 - TB.WET['dark']))), peak, once))
json.dump(rows, open(os.path.join(HERE, 'out', 'checked.json'), 'w'), indent=1)

print('\n3 files'); px = 0; names = {k + '.vmat' for k in list(TB.MAT) + list(TB.DECAL)}; ok({f for f in os.listdir(TEX) if f.endswith('.vmat')} == names, 'wrong set of .vmat files'); ok(json.load(open(os.path.join(HERE, 'materials.json'))) == json.loads(json.dumps(vmats.rows())), 'materials.json is not what table.py says: run vmats.py')
for k, M in TB.MAT.items():
    t_ = open('%s/%s.vmat' % (TEX, k)).read(); [ok(vmats.has(t_, a, b), '%s: %s is not "%s"' % (k, a, b)) for a, b in vmats.params(k, M).items()]; ok(re.search(r'PhysicsSurfaceProperties"?\s+"%s"' % TB.surface(M), t_), k + ': surface sound')
for f in sorted(os.listdir(TEX)):
    if f.endswith('.vmat'):
        for q in set(re.findall(r'"(materials/[^"]+\.png)"', open(os.path.join(TEX, f)).read())): ok(os.path.exists(os.path.join(HERE, 'out', 'addon', q)), '%s names %s' % (f, q))
    elif f.endswith('.png'): a = cv2.imread(os.path.join(TEX, f), cv2.IMREAD_UNCHANGED); px += a.shape[0] * a.shape[1] * (.5 if a.ndim == 2 else 1) * 1.33; ok(all(s & (s - 1) == 0 for s in a.shape[:2]), f + ': size not a power of two')
for k, o in TB.DECAL.items():                                                                               # overlays: something is there, not everything, no loud colour, soft at the borders, dense edge below
    c, m = cv2.imread('%s/%s_color.png' % (TEX, k)), cv2.imread('%s/%s_mask.png' % (TEX, k), 0); n_ = m.shape[0]; L = lab(LIN(c[::4, ::4, ::-1] / 255.)); w_ = m[::4, ::4] / 255. + 1e-6; ch = float((np.hypot(L[..., 1], L[..., 2]) * w_).sum() / w_.sum()); ok(m.max() > 60 and .005 < m.mean() / 255 < .80, '%s: mask %.3f' % (k, m.mean() / 255)); ok(ch < 25, '%s: colour too strong %.0f' % (k, ch)); ok(c.shape[1] * o['size'][1] == c.shape[0] * o['size'][0], k + ': proportions')
    if not o.get('tile'): ok(max(m[0].max(), m[-1].max(), m[:, 0].max(), m[:, -1].max()) < 8, k + ': cut off at the border')
    else: ok(np.abs(m[:, 0].astype(int) - m[:, -1]).mean() < 3 * np.abs(m[:, 1:].astype(int) - m[:, :-1]).mean() + 4, k + ': seam along the line')
    if 'dense at' in o['what']: ok(m[-n_ // 8:].mean() > 5 * m[:n_ // 8].mean() and 'v = 1' in o['what'], k + ': dense edge is not at the bottom')
f_ = PL.slab_uv; ok([PL.slab_cell(450, 200), PL.slab_cell(10, 0), PL.slab_cell(-1, -151)] == [(1, 1), (0, 0), (-1, -1)], 'slab_cell')
for i in range(6):
    for j in range(-2, 3):
        q = [f_(300 * i + a, 300 * j - 150 + b, i, j) for a, b in ((0, 0), (300, 0), (300, 300), (0, 300))]; ok(sorted((round(u - i, 6), round(-v - j, 6)) for u, v in q) == [(0, 0), (0, 1), (1, 0), (1, 1)], 'slab_uv: corners of slab %d %d' % (i, j))
i, j = next((i, j) for i in range(50) for j in range(5) if PL.slab_turn(i, j) == 0); ok(f_(300 * i, 300 * j + 100, i, j)[1] < f_(300 * i, 300 * j - 100, i, j)[1], 'slab_uv: v must fall to the left'); ok(len({PL.slab_turn(i, j) for i in range(20) for j in range(5)}) == 8, 'slab_turn'); br_ = np.mean([PL.slab_broken(i, j) for i in range(40) for j in range(40)]); ok(.15 < br_ < .30, 'slab_broken %.2f' % br_)
for kd in ('sett', 'asphalt', 'slab', 'lane', 'market'):
    p_, q_ = PL.paint(kd, 56, 170), PL.paint(kd, 0, 170); ok(all(0 <= v <= 1 for v in p_ + q_), 'paint ' + kd); ok(kd == 'market' or p_[1] > q_[1] + .2, 'paint %s: no wear under the tracks' % kd); ok(kd not in ('sett', 'asphalt', 'market') or max(PL.paint(kd, t_, 170, 1, 1)[1] for t_ in range(0, 171, 5)) <= .45, 'paint %s: silt covers the stones' % kd); ok(PL.paint(kd, 0, 170, wet=0)[2] < .01 and PL.paint(kd, 56, 170, wet=1)[2] > .5, 'paint %s: wetness' % kd)
print('  %d .vmat, about %.0f MB of graphics memory with mip levels (one byte a point for colour and normal, half for grey)' % (len(names), px / 1e6))
print('\n4 places'); d = json.load(open(os.path.join(HERE, '..', '..', 'data', 'layout_blockout.json'))); M = PL._Map(d); P, Q = PL.place(d), PL.strips(d); # asked again with a picture of the map, not with the rules of place.py: 4 u a point, houses, water without bridges, stair wells and the pit
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools')); B = np.zeros((2300, 2800), np.uint8); at = lambda p: [int(round((p[0] + 5600) / 4 * 16)), int(round((p[1] + 4600) / 4 * 16))]; PY = lambda p, v: cv2.fillPoly(B, [np.array([at(q) for q in p], np.int32)], v, cv2.LINE_8, 4)
def band(l, w): [PY(PL._rect(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (math.dist(a[:2], b[:2]), w), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))), v_) for a, b in zip(l, l[1:])]
v_ = 1; [band(w['line'], w['w']) for w in d['water']]; v_ = 0; [band(b['line'], b['w']) for b in d['bridges']]
for b in d['buildings']: PY(b['poly'] if b.get('poly') else [(b['box'][0], b['box'][1]), (b['box'][2], b['box'][1]), (b['box'][2], b['box'][3]), (b['box'][0], b['box'][3])] if b.get('box') else PL._rect(b['at'], b['size'], b.get('yaw', 0)), 2)
[PY(b['poly'], 3) for b in d.get('blocked', [])]; [PY([(p['at'][0] + p['r'] * math.cos(k / 4), p['at'][1] + p['r'] * math.sin(k / 4)) for k in range(25)], 3) for p in d['terrain']['plateaus'] if p.get('blend', 256) < 16 and p.get('r')]; B[ndi.binary_erosion(B > 0, iterations=2) == 0] = 0
def under(q): q = np.array(q); lo, hi = q.min(0), q.max(0); x0, y0, x1, y1 = [int(v) for v in ((lo[0] + 5600) / 4 - 1, (lo[1] + 4600) / 4 - 1, (hi[0] + 5600) / 4 + 2, (hi[1] + 4600) / 4 + 2)]; w = np.zeros((y1 - y0, x1 - x0), np.uint8); cv2.fillConvexPoly(w, np.array([[int((p[0] + 5600) / 4 - x0), int((p[1] + 4600) / 4 - y0)] for p in q], np.int32), 1); return B[y0:y1, x0:x1][w > 0]
kinds = {1: 'water', 2: 'a house', 3: 'a stair well or the pit'}
for o, qs in [(o, [PL._rect(o['pos'], [v * o['scale'] * .8 for v in o['size']], o['yaw'])]) for o in P] + [(o, PL.quads(o)) for o in Q]: v = np.concatenate([under(q) for q in qs]); ok((v > 0).mean() < .04, '%s near %s lies over %s' % (o['part'], o.get('pos') or o['line'][0], kinds.get(int(v.max()) if len(v) else 0))); ok('deck' not in o or all((M.on(p) is not None) == (o['deck'] is not None) for p in o['line']), '%s: wrong deck mark' % o['part'])
bare = {k: d[k] for k in ('roads', 'buildings')}; ok(len(PL.strips(bare)) > 0 and isinstance(PL.place(bare), list), 'a layout with few keys')
ok(PL.place(d) == P, 'place gives another answer the second time'); [ok(all(math.dist(a, b) > 1 for a, b in zip(o['line'], o['line'][1:])), 'strip %s has a double point' % o['part']) for o in Q]; R = [(PL._rect(o['pos'], [v * o['scale'] for v in o['size']], o['yaw']), o['lift'], o['part'] + str(id(o))) for o in P]; Z = []
for o in Q:
    Z += [(q, o['lift'], o['part'] + str(id(o))) for q in PL.quads(o)]
CNT = {k: 0 for k in TB.DECAL}
for o in P: CNT[o['part']] += 1
for o in Q: CNT[o['part']] += PL._cum(o['line'])[-1]
NOT = {'cf_d_scrape', 'cf_d_tyre', 'cf_d_grassedge', 'cf_d_tarseal', 'cf_d_saltdrift'}; [ok(v > (4 if k in PL.SIZE else 1000) if k not in NOT else v == 0, 'overlay %s is placed %d times or units' % (k, v)) for k, v in CNT.items()]; ok({o['part'] for o in Q if o['deck']} & {'cf_d_track_hard', 'cf_d_track_old', 'cf_d_track'}, 'no tracks on the bridges'); ok(all(.7 <= o['lift'] <= 4.4 for o in P + Q), 'lift')
for b in d['bridges']:                                                                                      # what is marked as on a bridge lies between its ends
    l = [np.array(q[:2], float) for q in b['line']]; [ok((np.array(p) - l[0]) @ (l[1] - l[0]) > -1 and (np.array(p) - l[-1]) @ (l[-2] - l[-1]) > -1, '%s marked as on %s lies beyond its end' % (o['part'], b['id'])) for o in Q if o['deck'] == b['id'] for p in o['line']]
def gen_stations(q, step=84.0):
    """the rule of shapes.stations"""
    k = [0.0] + [v for v in q if 4 < v < q[-1] - 4] + [q[-1]]; o = [0.0]
    for a, b in zip(k, k[1:]): n = max(1, math.ceil((b - a) / step - 1e-9)); o += [a + (b - a) * i / n for i in range(1, n + 1)]
    return o
def gen_edge(p, t):
    """the mitre of ground_mesh.Sheet.road"""
    o = []; un = lambda a, b: ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
    for i in range(len(p)): a = un(p[i - 1], p[i]) if i else un(p[0], p[1]); b = un(p[i], p[i + 1]) if i < len(p) - 1 else a; v = (-(a[1] + b[1]), a[0] + b[0]); k = 2 / max(.5, v[0] ** 2 + v[1] ** 2); o.append((p[i][0] + v[0] * k * t, p[i][1] + v[1] * k * t))
    return o
for r in d['roads']:                                                                                        # slab roads: cut at every joint, no piece folded, every piece on one slab
    if r['surface'] != 'slab': continue
    ln = [tuple(q[:2]) for q in r['line']]; cu = PL._cum(ln); L_ = cu[-1]; own = gen_stations(cu); st, drop = PL.slab_stations(ln, r['w'] / 2, own); C_ = [PL._at(ln, cu, v)[0] for v in st]; hw = r['w'] / 2; A, B_ = gen_edge(C_, hw), gen_edge(C_, -hw); a0 = [PL._at(ln, cu, v)[0] for v in own]; was = sum((E1_[i + 1][0] - E1_[i][0]) * (a0[i + 1][0] - a0[i][0]) + (E1_[i + 1][1] - E1_[i][1]) * (a0[i + 1][1] - a0[i][1]) < 0 for E1_ in (gen_edge(a0, hw), gen_edge(a0, -hw)) for i in range(len(a0) - 1)); ok(all(300 * k in st for k in range(1, int(L_ // 300) + 1)), r['id'] + ': a joint is not cut'); ok(all(math.floor(a / 300 + 1e-9) == math.floor(b / 300 - 1e-9) for a, b in zip(st, st[1:])), r['id'] + ': a piece lies over a joint')
    fold = [round(st[i]) for i in range(len(st) - 1) for E1_ in (A, B_) if (E1_[i + 1][0] - E1_[i][0]) * (C_[i + 1][0] - C_[i][0]) + (E1_[i + 1][1] - E1_[i][1]) * (C_[i + 1][1] - C_[i][1]) < 0]; ok(len(fold) <= was, '%s: folded at s = %s' % (r['id'], fold)); print('  %s: %d cross joints, %d bends left out: %s; folded pieces %d (the generator alone: %d)' % (r['id'], int(L_ // 300), len(drop), [round(v) for v in drop], len(fold), was))
import collections; grid = collections.defaultdict(list)
for i, (q, z, n) in enumerate(R + Z): xs, ys = zip(*q); [grid[gx, gy].append(i) for gx in range(int(min(xs) // 128), int(max(xs) // 128) + 1) for gy in range(int(min(ys) // 128), int(max(ys) // 128) + 1)]
E_ = [([(sum(x for x, _ in q) / 4 + (x - sum(x for x, _ in q) / 4) * .96, sum(y for _, y in q) / 4 + (y - sum(y for _, y in q) / 4) * .96) for x, y in q], z, n) for q, z, n in R + Z]; pairs = {(i, j) for c in grid.values() for i in c for j in c if i < j}; hit = [(E_[i][2][:14], E_[j][2][:14], [round(v) for v in E_[i][0][0]]) for i, j in pairs if abs(E_[i][1] - E_[j][1]) < .5 and E_[i][2] != E_[j][2] and PL._meet(E_[i][0], E_[j][0])]; print('  pairs of overlays at the same height that touch:', len(hit), collections.Counter(tuple(sorted(h[:2])) for h in hit).most_common(6)); ok(not hit, 'overlays would flicker, first %s' % (hit[:1],)); tri = 2 * len(P) + sum(2 * (len(o['line']) - 1) for o in Q); print('  %d single overlays, %d strips, %d triangles in all' % (len(P), len(Q), tri)); ok(tri < 12000, 'too many overlay triangles')
MT = PL.mats(); [ok('cf_g_' + os.path.basename(v[0])[5:-5] in TB.MAT and v[1] == TB.LAYER[TB.MAT[os.path.basename(v[0])[:-5]]['layers'][0]][1], 'place.mats: ' + k) for k, v in MT.items()]; ok(len(MT) == len(TB.MAT), 'place.mats does not name every material')
for a, i, b, j in (('cf_g_field', 0, 'cf_g_dirt', 0), ('cf_g_dirt', 1, 'cf_g_mud', 0), ('cf_g_dirt', 2, 'cf_g_mud', 1), ('cf_g_field', 2, 'cf_g_dirt', 1)):                       # shared layers lie in the same place, read back from the files
    def where(k, i, p=(731.0, -412.0)):
        q = open(os.path.join(TEX, k + '.vmat')).read(); g = lambda n: float(re.search(r'"?%s%d"?\s+"\[?([-\d.]+)' % (n, i + 1), q).group(1)); u = TB.LAYER[TB.MAT[k]['layers'][0]][1]; s, r, c = g('g_vTexCoordScale'), math.radians(g('g_flTexCoordRotation')), g('g_vTexCoordCenter'); x, y = p[0] / u - c, p[1] / u - c; return (x * math.cos(r) - y * math.sin(r)) * s + c, (x * math.sin(r) + y * math.cos(r)) * s + c, TB.MAT[k]['layers'][i]
    A, B = where(a, i), where(b, j); ok(A[2] == B[2] and math.dist(A[:2], B[:2]) < .01, 'shared layer jumps between %s and %s' % (a, b))
print('\n5 kerb and gutter strips')
for nm, f, kw in (('kerb', edges.kerb, {}), ('kerb round', edges.kerb, dict(loop=True)), ('gutter', edges.gutter, {})):
    V, Fc, U, K = f([(0, 0), (200, 0), (380, 90)] + ([(200, 300)] if kw else []), **kw); V = np.array(V); nz = [np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]]) for q in Fc]; E1 = collections.Counter((a, b) for q in Fc for a, b in zip(q, q[1:] + q[:1])); lone = [e for e in E1 if (e[1], e[0]) not in E1 or E1[e] > 1]
    if 'kerb' in nm: vol = sum(np.dot(V[q[0]], np.cross(V[q[k]], V[q[k + 1]])) for q in Fc for k in range(1, len(q) - 1)) / 6; ok(not lone, nm + ': %d open edges' % len(lone)); ok(vol > 0, nm + ': inside out')
    else: ok(all(v[2] > -1e-6 for v in nz), nm + ': a face looks down'); ok(V[:-3, 2].max() > 0, nm + ': buried')
    ok(V[:, 2].max() < 12.01, nm + ': too high'); q0 = U[2] if 'kerb' in nm else U[0]; ok(q0[0][1] <= 0, nm + ': v counts upwards'); flat = [abs(np.dot(V[q[3]] - V[q[0]], v / np.linalg.norm(v))) for q, v in zip(Fc, nz)]; print('  %s: %d faces, highest %.2f u, bent quads at most %.2f u' % (nm, len(Fc), V[:, 2].max(), max(flat))); ok(V[:, 2].max() <= 12, nm + ': higher than 12 u')
RM = os.path.join(HERE, 'README.md'); t_ = open(RM, encoding='utf-8').read(); a_, b_ = t_.index('<!-- numbers -->'), t_.index('<!-- /numbers -->'); cnt = 'Overlays: %d single, %d strips, %d triangles.' % (len(P), len(Q), tri)
new = '<!-- numbers -->\n| Layer | Wanted | Measured in the picture | Lab distance | Roughness |\n|---|---|---|---|---|\n' + '\n'.join('| `%s` | %s | %s | %.2f | %.2f |' % (n, w + ('' if n in DESIGN else ' (own)'), g, x, r) for n, (w, g, x, r) in sorted(MEAS.items())) + '\n\n| Material as painted | Mean colour | Lab distance to layer A or B | Repeat | Free variation |\n|---|---|---|---|---|\n' + '\n'.join('| `%s` | %s | %s | %.2f | %.2f |' % (k, v[0], v[1] or 'mix', v[2], v[3]) for k, v in rows.items()) + '\n\nGraphics memory about %.0f MB with mip levels. %s\n' % (px / 1e6, cnt)
if '--write' in sys.argv: open(RM, 'w', encoding='utf-8', newline='\n').write(t_[:a_] + new + t_[b_:]); print('\nREADME numbers written')
else:
    N1, N2 = [[float(v) for v in re.findall(r'\| (\d+\.\d+)', q)] for q in (t_[a_:b_], new)]; ok(cnt in t_, 'README: overlay counts differ (check.py --write)'); ok(len(N1) == len(N2) and all(abs(x - y) <= .2 for x, y in zip(N1, N2)), 'README: numbers differ by more than 0.2 (check.py --write)')
print('\n%d checks passed, %d failed' % (n_ok, len(bad))); sys.exit(bool(bad))
