"""The river as the layout has it (`bridges`, `river_parts`): each bridge on its own line with its own width, heights and parapets, the quays with openings for their stairs,
piers, weir, the blown bridge. river(L) -> [dict(id, kind, at, yaw, z, fn(lod) -> dict(body, trim, extra, ramp))]; banks are terrain and left to the map. AI-generated (Claude) for skink52."""
import math
import numpy as np
from house import Ctx, key_rng
from atlas import strip_h
from river import stone_bridge, foot_bridge, quay, masonry, slab_top, stone_box, pack

CONC = (.60, .60, .57)          # the colour of old concrete, on the roughcast strip


def side_faces(c, P, z0, z1, tag, stone, tint):
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]; j = (k + 1) % len(P); l = math.dist(a, b)
        if l < .02: continue
        at = lambda s, z, a=a, b=b, l=l: (a[0] + (b[0] - a[0]) * s / l, a[1] + (b[1] - a[1]) * s / l, z)
        if stone: masonry(c, at, [(0, z0[k]), (l, z0[j]), (l, z1[j]), (0, z1[k])], tag)
        else: m = min(z0); c.strip('rough', [at(0, z0[k]), at(l, z0[j]), at(l, z1[j]), at(0, z1[k])], [0, l, l, 0], [4 + z0[k] - m, 4 + z0[j] - m, 4 + z1[j] - m, 4 + z1[k] - m], 91.0 * k, 'body', tint, tag=tag)


def flat(c, P, z, tag, up, stone, tint, boards=False):
    """top or underside of four corners, laid in bands a strip can hold"""
    q = np.array([[*p, h] for p, h in zip(P, z)], float)
    if stone: slab_top(c, q, tag, up); return
    st = 'boards' if boards else 'rough'; H = strip_h(st) - (0 if boards else 6); d = max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1])); n = max(1, int(math.ceil(d / H - .02)))
    for i in range(n):
        a, b = i / n, (i + 1) / n; f = [q[0] + (q[3] - q[0]) * a, q[1] + (q[2] - q[1]) * a, q[1] + (q[2] - q[1]) * b, q[0] + (q[3] - q[0]) * b]; e = q[1] - q[0]; e = e / np.linalg.norm(e); g = np.cross((0, 0, 1.0), e); us = [float((p - q[0]) @ e) for p in f]; vs = [float((p - f[0]) @ g) for p in f]; m = min(vs); k = min(1.0, H / max(max(vs) - m, 1e-6)); vs = [(0 if boards else 3) + (v - m) * k for v in vs]
        c.strip(st, f if up else f[::-1], us if up else us[::-1], vs if up else vs[::-1], 83.0 * i, 'body', (1, 1, 1) if boards else tint, tag=tag)


def hexa(c, P, z0, z1, tag, stone=False, tint=CONC, boards=False):
    """a closed block on four corners (counter-clockwise); z0, z1: heights of the corners, or one for all"""
    z0, z1 = ([v] * 4 if np.isscalar(v) else list(v) for v in (z0, z1)); P = [tuple(map(float, p)) for p in P]
    if sum(P[k][0] * P[(k + 1) % 4][1] - P[(k + 1) % 4][0] * P[k][1] for k in range(4)) < 0: P, z0, z1 = P[::-1], z0[::-1], z1[::-1]
    side_faces(c, P, z0, z1, tag, stone, tint); flat(c, P, z1, tag, True, stone, tint, boards); flat(c, P, z0, tag, False, stone, tint)


def offsets(L, d):
    """the line shifted sideways by d (left +), mitred at its bends"""
    L = np.array(L, float); t = np.diff(L, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); n = np.c_[-t[:, 1], t[:, 0]]; m = np.vstack([n[:1], (n[:-1] + n[1:]) / 2 if len(n) > 1 else np.zeros((0, 2)), n[-1:]]); return L + d * m / (m * m).sum(1, keepdims=True)


def concrete_bridge(line, width, z, thick, parapet, clear, piles=(), torn=(False, False), seed=1, lod=0):
    """a slab on piles along any line. torn: a blown end, with fingers of concrete and bent bars"""
    c = Ctx(lod); w = width / 2; edge = (width - clear) / 2 if parapet else 0.0; k = 0; r = key_rng(seed, 'torn'); line = np.array(line, float); D = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    if len(z) != len(line): f = np.linspace(0, D[-1], len(z)); s = np.unique(np.r_[D, f].round(2)); line = np.c_[np.interp(s, D, line[:, 0]), np.interp(s, D, line[:, 1])]; z = np.interp(s, f, z)
    l, i_l, i_r, r_ = offsets(line, w), offsets(line, w - edge), offsets(line, -w + edge), offsets(line, -w)
    for i in range(len(line) - 1):
        za, zb = float(z[i]), float(z[i + 1]); hexa(c, [r_[i], r_[i + 1], l[i + 1], l[i]], [za - thick, zb - thick, zb - thick, za - thick], [za, zb, zb, za], 'solid%d' % k); k += 1
        if parapet:
            for a, b in ((r_, i_r), (i_l, l)): hexa(c, [a[i], a[i + 1], b[i + 1], b[i]], [za, zb, zb, za], [za + parapet, zb + parapet, zb + parapet, za + parapet], 'solid%d' % k); k += 1
    for e, on in enumerate(torn):
        if not on: continue
        i, j = (0, 1) if e == 0 else (-1, -2); t = line[i] - line[j]; t /= np.linalg.norm(t); n = np.array([-t[1], t[0]]); zz = float(z[i]); m = max(3, int(width / 34)); y = -w; q = np.sort(np.r_[-w, r.uniform(-w + 12, w - 12, m), w]); q = [v for u, v in enumerate(q) if u == 0 or v - q[u - 1] > 9 or v == w]
        for a, b in zip(q[:-1], q[1:]):
            if b - a < 6: continue
            g = float(r.uniform(5, 34)); g2 = float(np.clip(g + r.uniform(-9, 9), 3, 38)); dz = float(r.uniform(1, 6)); p0, p1 = line[i] + n * a, line[i] + n * b; hexa(c, [p0, p0 + t * g, p1 + t * g2, p1], [zz - thick] * 4, [zz, zz - dz, zz - dz, zz], 'solid%d' % k); k += 1
            if lod < 2:
                for s in np.arange(a + 5, b - 3, 11.0):          # reinforcing bars, bent down
                    h = float(r.uniform(12, 30)); o = np.array([*(line[i] + n * s + t * (min(g, g2) - 3)), zz - thick * .55]); d1 = np.array([*(t * h), float(r.uniform(-7, 4))]); c.box(o, d1, np.array([*(n * 1.3), 0]), (0, 0, 1.3), 'zinc', 'xXyYzZ' if lod == 0 else 'yYZ', u0=s); c.box(o + d1, np.array([*(t * h * .4 + n * float(r.uniform(-5, 5))), -h * .7]), np.array([*(n * 1.3), 0]), np.array([*(t * 1.3), 0]), 'zinc', 'xXyYzZ' if lod == 0 else 'yYZ', u0=s) if lod == 0 else None
    for P, a, b in piles: hexa(c, P, a, b, 'solid%d' % k); k += 1
    return pack(c, 'concrete bridge')


def cut_steps(w, z0, z1, run, lod=0):
    """a stair cut into the bank: x runs inland from the quay's face, from the bed up to the town"""
    c = Ctx(lod); n = max(2, int(round((z1 - z0) / 11.0))); h, d = (z1 - z0) / n, run / n; y = w / 2; t = 'solid0'; low = z0 - 12
    for s, f in ((-y, False), (y, True)):
        for i in range(n): masonry(c, lambda u, zz, s=s: (u, s, zz), [(d * i, low), (d * (i + 1), low), (d * (i + 1), z0 + h * (i + 1)), (d * i, z0 + h * (i + 1))], t, flip=f)
    for i in range(n):
        a, b = d * i, d * (i + 1); lo, hi = z0 + h * i, z0 + h * (i + 1); c.strip('stone', [(a, y, lo), (a, -y, lo), (a, -y, hi), (a, y, hi)], [0, w, w, 0], [.5, .5, .5 + h, .5 + h], 80.0 * (i % 4), 'body', tag=t); slab_top(c, [(a, -y, hi), (b, -y, hi), (b, y, hi), (a, y, hi)], t)
    masonry(c, lambda u, zz: (0.0, u, zz), [(-y, low), (y, low), (y, z0), (-y, z0)], t, flip=True); masonry(c, lambda u, zz: (run, u, zz), [(-y, low), (y, low), (y, z1), (-y, z1)], t)
    for k, s in enumerate((-1, 1)): a, b = sorted((s * y, s * (y + 16))); stone_box(c, 0.0, run, a, b, low, z1, 'solid%d' % (k + 1), base=(low, low))
    o = pack(c, 'steps'); o['ramp'] = dict(kind='steps_ramp', pts=[[x, u, zz] for u in (-y, y) for x, zz in ((-d, z0), (0, z0 - 4), (run, z1 - 4), (run, z1), (run - d, z1))][:10]); return o


def pier(P, z0, z1, stone, boards=False, lod=0):
    c = Ctx(lod); hexa(c, P, z0, z1, 'solid0', stone=stone, boards=boards); return pack(c, 'pier')


def weir(line, w, z0, z1, gaps, lod=0):
    """a crest of stone with a torn sluice bay"""
    c = Ctx(lod); a, b = (np.array(p, float) for p in line[:2]); l = np.linalg.norm(b - a); t = (b - a) / l; n = np.array([-t[1], t[0]]); cut = sorted((float((np.array(g[:2]) - a) @ t) - g[2] / 2, float((np.array(g[:2]) - a) @ t) + g[2] / 2) for g in gaps); x = 0.0; k = 0
    for s0, s1 in cut + [(l, l)]:
        if s0 - x > 4: hexa(c, [a + t * x - n * w / 2, a + t * s0 - n * w / 2, a + t * s0 + n * w / 2, a + t * x + n * w / 2], z0, z1, 'solid%d' % k, stone=True); k += 1
        for s in ((s0 - 9, s1 + 9) if s1 > s0 else ()): p = a + t * s; hexa(c, [p - t * 9 - n * (w / 2 + 3), p + t * 9 - n * (w / 2 + 3), p + t * 9 + n * (w / 2 + 3), p - t * 9 + n * (w / 2 + 3)], z1 - 6, z1 + 40, 'solid%d' % k, stone=True); k += 1          # the posts of the sluice
        x = s1
    return pack(c, 'weir')


def river(L):
    out = []; parts = L.get('river_parts') or []; rel = lambda p, o: (p[0] - o[0], p[1] - o[1]); own = lambda b: [q for q in parts if q.get('kind') == 'pier' and q.get('bridge') == b]; W = [np.array(w['line'], float) for w in (L['water'] if isinstance(L.get('water'), list) else [L['water']] if L.get('water') else []) if w.get('line')]
    def add(id_, kind, at, yaw, fn, z=0.0): out.append(dict(id=id_, kind=kind, at=[float(v) for v in at], yaw=float(yaw), z=z, fn=fn))
    for b in L.get('bridges') or []:
        ln = np.array(b['line'], float); wd = float(b.get('width') or b.get('w') or 440); z = b.get('deck_z', b.get('z', 0)); z = [float(z)] * 2 if np.isscalar(z) else [float(v) for v in z]; mid = (ln[0] + ln[-1]) / 2; d = ln[-1] - ln[0]; l = float(np.linalg.norm(d)); yaw = math.degrees(math.atan2(d[1], d[0])); note = (b.get('note') or '').lower(); ps = own(b['id']); bed = min([float(q['z0']) for q in ps] + [-90.0]); kind = b.get('kind') or ('road' if b.get('tank') else 'foot'); par = float(b.get('parapet', 44 if kind == 'road' else 0) or 0)
        if kind == 'road' and 'concrete' not in note and len(ln) == 2: add(b['id'], kind, mid, yaw, lambda lod, l=l, wd=wd, z=z, bed=bed, par=par, b=b: stone_bridge(l, wd, tuple(z), bed=bed - 6, parapet=par, thick=(wd - float(b.get('clear', wd - 40))) / 2 + 1.4, lod=lod)); continue
        if kind == 'foot' and len(ln) == 2: add(b['id'], kind, mid, yaw, lambda lod, l=l, wd=wd, z=z, bed=bed, par=par: foot_bridge(l, wd, tuple(z), par if par else 0.0, bed - 6, lod=lod)); continue
        blown = kind == 'blown'; torn = (False, False)
        if blown: way = 'under' in b and not b['under']; o = [q for q in L['bridges'] if q['id'] != b['id'] and q.get('kind') == 'blown']; near = lambda p: min(min(np.linalg.norm(np.array(e) - p) for e in q['line']) for q in o) if o else 1e9; torn = (True, True) if way else (near(ln[0]) < near(ln[-1]), near(ln[-1]) <= near(ln[0]))
        P = [([rel(p, mid) for p in q['poly'][:4]], float(q['z0']) - 6, float(q['z1'])) for q in ps if len(q['poly']) >= 4]; add(b['id'], kind, mid, 0.0, lambda lod, ln=ln - mid, wd=wd, z=z, b=b, par=par, P=P, torn=torn: concrete_bridge(ln, wd, z, float(b.get('thick', 20)), par, float(b.get('clear', wd - 24)), P, torn, b['id'], lod))
    steps = [q for q in parts if q.get('kind') == 'steps']
    for q in parts:
        k = q.get('kind'); z0, z1 = float(q.get('z0', -80)), float(q.get('z1', 0)); note = (q.get('note') or '').lower()
        if k == 'steps': a, b = (np.array(p, float) for p in q['line'][:2]); d = b - a; add(q['id'], k, a, math.degrees(math.atan2(d[1], d[0])), lambda lod, q=q, z0=z0, z1=z1, d=d: cut_steps(float(q.get('w', 68)), z0, z1, float(np.linalg.norm(d)), lod))
        if k == 'weir': o = np.array(q['line'][0], float); add(q['id'], k, o, 0.0, lambda lod, q=q, z0=z0, z1=z1, o=o: weir([rel(p, o) for p in q['line']], float(q.get('w', 44)), z0 - 6, z1, [(*rel(g, o), g[2]) for g in q.get('gaps', [])], lod))
        if k == 'pier' and not q.get('bridge') and len(q['poly']) == 4: o = np.mean(np.array(q['poly'], float), 0); wood = 'plank' in note or 'landing' in note; add(q['id'], k, o, 0.0, lambda lod, q=q, z0=z0, z1=z1, o=o, wood=wood: pier([rel(p, o) for p in q['poly']], z0, z1, not wood, wood, lod))
        if k == 'quay':
            ln = np.array(q['line'], float)
            for i, (a, b) in enumerate(zip(ln[:-1], ln[1:])):
                d = b - a; l = float(np.linalg.norm(d)); t = d / l; m = (a + b) / 2; n = np.array([t[1], -t[0]]); wat = min((p for w in W for p in [w[j] + (w[j + 1] - w[j]) * f for j in range(len(w) - 1) for f in np.linspace(0, 1, 9)]), key=lambda p: np.linalg.norm(p - m), default=m + n)
                if (wat - m) @ n < 0: a, b, t, n = b, a, -t, -n          # the river lies on the right hand
                cut = sorted((s - float(g.get('w', 68)) / 2, s + float(g.get('w', 68)) / 2) for g in steps for p in [np.array(g['line'][0], float) - a] for s in [float(p @ t)] if abs(p @ n) < 30 and 0 < s < l); x = 0.0; j = 0
                for s0, s1 in cut + [(l, l)]:
                    if s0 - x > 8: c_ = a + t * (x + s0) / 2; add('%s_%d%s' % (q['id'], i, 'abcdef'[j]), k, c_, math.degrees(math.atan2(t[1], t[0])), lambda lod, g=s0 - x, z0=z0, z1=z1: quay(g, z0 - 6, z1, lod=lod)); j += 1
                    x = s1
            for i in range(1, len(ln) - 1): o = ln[i]; add('%s_post%d' % (q['id'], i), k, o, 0.0, lambda lod, z0=z0, z1=z1: pier([(-15, -15), (15, -15), (15, 15), (-15, 15)], z0 - 6, z1 + 3, True, lod=lod))
    return out


def export_item(out, used, it):
    """writes one piece. -> (numbers for the list, faults)"""
    import os, json
    from export import world, write_model, REL; from check import open_edges, coplanar, uv_ok, volume; from mesh import Mesh
    rel = REL + '/river'; d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); M = [it['fn'](l) for l in (0, 1, 2)]; b = M[0]['body']; e = []; ts = sorted(set(b.tag), key=lambda t: int(t[5:]))
    for t in ts:
        m = b.select(tag=t); z_ = m.bounds()[0][2]; oe = [x for x in open_edges(m) if not (x[0][2] < z_ + .05 and x[1][2] < z_ + .05)]; e += ['%s %d open edges %s' % (t, len(oe), [tuple(float(round(q, 1)) for q in p) for p in oe[0][:2]])] if oe else []; e += ['%s inside out' % t] if volume(m) <= 0 and not any(x[0][2] < z_ + .05 for x in open_edges(m)) else []
    for i, m in enumerate(M):
        if m['trim'].P: z = coplanar([b, m['trim']]); e += ['lod%d %d coplanar %s' % (i, len(z), z[0])] if z else []; e += ['uv'] if uv_ok(m['trim']) else []
    e += ['uv'] if uv_ok(b) else []; hulls = [M[0]['ramp']] if 'ramp' in M[0] else []; mdl = write_model(out, rel, it['id'], [m['trim'] for m in M], Mesh(), hulls) if M[0]['trim'].P else None
    json.dump(dict(shell=[world(b.select(tag=t), used) for t in ts], extra=[], trim=dict(model=mdl, bakelighting=0) if mdl else None, hulls=hulls), open(os.path.join(d, it['id'] + '.json'), 'w'), separators=(',', ':'), default=float); return dict(id=it['id'], kind=it['kind'], file='%s/%s.json' % (rel, it['id']), at=it['at'], yaw=it['yaw'], z=it['z'], shell=b.tris(), trim=[m['trim'].tris() for m in M]), e


if __name__ == '__main__':
    import sys, json, tempfile
    from town import LAYOUT
    L = json.load(open(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1][0] != '-' else LAYOUT)); T = tempfile.mkdtemp(); bad = 0
    for it in river(L): r, e = export_item(T, {}, it); bad += bool(e); print('%-14s %-6s %6d %s %s' % (r['id'], r['kind'], r['shell'], r['trim'], '; '.join(e)[:300]))
    print('%d with faults' % bad)
