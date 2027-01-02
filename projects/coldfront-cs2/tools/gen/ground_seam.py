"""ground_seam.py: where two or three ground materials of mg_coldfront meet: finds every border in the terrain sheet, says how much it shows, and gives it an edge or a blend.

  L = borders(C, V, keep)      every line along which the class of the ground changes, or along which two stone pavings of one class meet with their rows at an angle -> [dict(kind, pair, line, length, ...)]
  courses(C, sh, look, roads)  before the sheet is cut for good: drafts it, finds the borders and lays a course of setts (two rows of stones along the line, a "Laeuferreihe") over every border of two hard
                               pavings and across every bridge end. A course is a strip of the sheet itself: nothing lies double, no step, no mesh more
  join(C, look, V, keep, ...)  after the paint: every corner that two materials share gets one share of snow, one wetness, one tone on both sides; where a hard road ends on open ground the snow closes over
                               the line, except where men and tanks cross it
  report(C, L)                 <out>/seams.json, the worst first
How a border is treated (TREAT): hard = course, turn = course, deck = course, edge = snow, soft = blend (both show the shared layer, ground_look.py), kerb = a row of kerb stones stands there already.
With COLDFRONT_GROUND2=1 seams.py of the cloud job `ground` treats the borders instead (ground_new.py); borders() and report() then only list them. AI-generated (Claude) for skink52. Checked offline."""
import json, math, os
import numpy as np
import shapes as S
import ground_mesh as M

HARD = ('sett', 'market', 'asphalt', 'slab', 'base', 'line', 'course'); ROWS = ('sett', 'market', 'slab', 'base')      # ROWS: pavings whose stones have a direction
SOFT = ('field', 'dirt', 'mud', 'lane', 'ditch', 'plough', 'stubble', 'crop', 'yard', 'salt', 'ballast')
HALF, LEAST = 13.0, 56.0                                    # half width of a course (two rows of stones), shortest border that gets one
TREAT = dict(hard='course', turn='course', deck='course', edge='snow', soft='blend', kerb='kerb', course='-')
SHOW = dict(hard=1.0, edge=.8, turn=.6, deck=1.0, soft=.35, kerb=.1, course=0.0)


def frame(q): return ('road', id(q.fr.road)) if isinstance(q.fr, M.Strip) else ('area', q.fr or 0)


def kind(p, q):
    a, b = p.z, q.z
    if 'course' in (a, b) or 'seam' in (a, b): return 'course'
    if a != b: return 'hard' if a in HARD and b in HARD else 'edge' if a in HARD or b in HARD else 'soft'
    return 'turn' if a in ROWS and frame(p) != frame(q) else None


def thin(ln, tol):
    """Douglas-Peucker"""
    if len(ln) < 3: return ln
    (ax, ay), (bx, by) = ln[0], ln[-1]; L = math.hypot(bx - ax, by - ay)
    d = [abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / L if L > 1e-6 else math.hypot(x - ax, y - ay) for x, y in ln[1:-1]]; k = int(np.argmax(d)) + 1
    return thin(ln[:k + 1], tol)[:-1] + thin(ln[k:], tol) if d[k - 1] > tol else [ln[0], ln[-1]]


def borders(C, V, keep, corner=48.0):
    """lines of borders; a line is broken where three materials meet and at corners over `corner` degrees"""
    own = {}
    for q, k in keep:
        for i in range(len(k)): own[(k[i - 1], k[i])] = q
    G = {}
    for (a, b), q in own.items():
        p = own.get((b, a))
        if p is None or a > b: continue
        t = kind(p, q)
        if not t: continue
        g = G.setdefault((t, *sorted((p.z, q.z))), {}); g.setdefault(a, []).append(b); g.setdefault(b, []).append(a)
    out = []
    for (t, a_, b_), g in sorted(G.items()):
        def straight(u, v, w): d0, d1 = np.subtract(V[v], V[u]), np.subtract(V[w], V[v]); return abs(math.degrees(math.atan2(d0[0] * d1[1] - d0[1] * d1[0], float(d0 @ d1)))) < corner
        done = set(); stop = {v for v, n in g.items() if len(n) != 2 or not straight(n[0], v, n[1])}
        for v0 in sorted(stop) + sorted(set(g) - stop):
            for w in sorted(g[v0]):
                if (v0, w) in done: continue
                ln = [v0, w]; done |= {(v0, w), (w, v0)}
                while ln[-1] not in stop and ln[-1] != v0:
                    n = [x for x in g[ln[-1]] if (ln[-1], x) not in done]
                    if not n: break
                    done |= {(ln[-1], n[0]), (n[0], ln[-1])}; ln.append(n[0])
                p = [V[i] for i in ln]; out.append(dict(kind=t, pair=(a_, b_), line=p, length=S.cum(p)[-1]))
    return out


def kerbed(C, L, runs):
    """a border with a row of kerb stones on it needs nothing more: the part of each border that lies within 16 u of one is set apart"""
    if not runs: return L
    from scipy.spatial import cKDTree
    P = np.array([S.at_s(r, s) for r in runs for s in np.arange(0, S.cum(r)[-1], 10.0)]); T = cKDTree(P); out = []
    for q in L:
        if q['kind'] in ('soft', 'course'): out.append(q); continue
        n = max(2, int(q['length'] // 12) + 1); s = np.linspace(0, q['length'], n); on = T.query(np.array([S.at_s(q['line'], x) for x in s]))[0] < 17; a = 0; cu = S.cum(q['line'])
        for i in range(1, n + 1):
            if i < n and on[i] == on[a]: continue
            e = s[i] if i < n else q['length']; pts = [S.at_s(q['line'], s[a])] + [p for p, c in zip(q['line'], cu) if s[a] + .5 < c < e - .5] + [S.at_s(q['line'], e)]
            if e - s[a] > 1: out.append(dict(q, line=pts, length=e - s[a], kind='kerb' if on[a] else q['kind'], was=q['kind']))
            a = i
    return out


def score(C, L):
    """how much a border shows: its length, what it parts, how near the ways of men and tanks and the flags are"""
    d = C.d; ways = [[k[:2] for k in q['line']] for q in d['foot_routes'] + d['tank_routes']] + [[f['at'][:2], f['at'][:2]] for f in d['flags']] + [[k[:2] for k in q['line']] for q in d['roads']]
    for q in L:
        n = max(1, int(q['length'] // 64)); P = np.array([S.at_s(q['line'], (i + .5) * q['length'] / n) for i in range(n)], float); D = np.min([C.core.line_dist(P[:, 0], P[:, 1], np.array(w, float))[0] for w in ways], 0)
        inn = np.array([S.inside(*p, d['boundary']) for p in P]); q['way'] = float(D.mean()); q['show'] = float((np.exp(-D / 420.0) * np.where(inn, 1, .06)).mean() * q['length'] * SHOW[q['kind']]); q['inside'] = bool(inn.any()); q['at'] = S.at_s(q['line'], q['length'] / 2)
    return sorted(L, key=lambda q: -q['show'])


def report(C, L, name='seams.json'):
    rows = [dict(kind=q['kind'], treat=q.get('treat', TREAT[q['kind']]), pair='/'.join(q['pair']), at=[round(v) for v in q['at']], length=round(q['length']), to_way=round(q['way']), show=round(q['show'], 1), a=[round(v) for v in q['line'][0]], b=[round(v) for v in q['line'][-1]]) for q in L if q['length'] > 8]
    with open(C.out + '/' + name, 'w', encoding='utf8') as f: f.write('[\n' + ',\n'.join(json.dumps(r) for r in rows) + '\n]\n')
    return rows


# ---------------------------------------------------------------- the course of setts
def lay(sh, line, at, half=HALF, bars=(), tag='course'):
    """one course as a strip of the sheet, under the shell holes and fords, over everything else"""
    n = len(sh.roads); sh.road(line, (-half, 0.0, half), 'course', step=56, bars=bars, tag=tag); r = sh.roads.pop(); sh.roads.insert(at, r)


def deck_ends(C):
    """a course across the road where a bridge begins: [(line, id)]"""
    out = []
    for b in C.d['bridges']:
        if b['id'].endswith('_way'): continue
        ln = [tuple(map(float, q[:2])) for q in b['line']]; hw = b['w'] / 2 + (4 if b.get('tank') else 2)
        for k, (p, q) in enumerate(((ln[0], ln[1]), (ln[-1], ln[-2]))):
            if b.get('kind') == 'blown' and (k == 1) == b['id'].endswith('_w'): continue
            L = math.dist(p, q); u = ((p[0] - q[0]) / L, (p[1] - q[1]) / L); n = (-u[1], u[0]); c = (p[0] + u[0] * HALF, p[1] + u[1] * HALF); out.append(([(c[0] - n[0] * hw, c[1] - n[1] * hw), (c[0] + n[0] * hw, c[1] + n[1] * hw)], b['id']))
    return out


def courses(C, sh, look, roads, bars=(), kerbs=(), lay_=True):
    """drafts the sheet, lists its borders, lays the courses. -> the list of borders as they were before. lay_=False: the list only (ground2.py treats the borders)"""
    V, keep = sh.draft(look); L = score(C, kerbed(C, borders(C, V, keep), kerbs)); at = next((i for i, r in enumerate(sh.roads) if r['tag'] in ('hole', 'ford')), len(sh.roads)); n = 0; done = []
    if not lay_: return L
    for q in sorted(L, key=lambda q: (q['kind'] == 'turn', -q['length'])):
        if q['kind'] not in ('hard', 'turn') or q['length'] < LEAST or not q['inside']:
            if q['kind'] in ('hard', 'turn'): q['treat'] = 'none: %s' % ('short' if q['inside'] else 'outside')
            continue
        ln = thin([tuple(p) for p in q['line']], 3.0); a, b = S.at_s(ln, 0), S.at_s(ln, S.cum(ln)[-1]); u0, u1 = np.subtract(ln[0], ln[1]), np.subtract(ln[-1], ln[-2]); u0, u1 = u0 / np.linalg.norm(u0), u1 / np.linalg.norm(u1)
        m = [S.at_s(ln, s) for s in np.linspace(0, S.cum(ln)[-1], max(3, int(q['length'] // 40)))]
        if done and np.mean([min(S.arc(o, p)[1] for o in done) < HALF * 1.2 for p in m]) > .6: q['treat'] = 'course (the one beside it)'; continue            # two borders side by side: one course is enough
        ln = [tuple(np.add(a, u0 * HALF * .5))] + ln[1:-1] + [tuple(np.add(b, u1 * HALF * .5))]; lay(sh, ln, at, bars=bars); done.append(ln); at += 1; n += 1
    ends = deck_ends(C)
    for ln, i in ends: lay(sh, ln, at, bars=bars, tag='course'); at += 1
    C.note('seams: %d borders found, %d courses of setts laid along %d u, %d across bridge ends; %d u covered by kerbs, %d u road edges under snow, %d u blended' % (len(L), n, sum(q['length'] for q in L if q['kind'] in ('hard', 'turn') and 'treat' not in q), len(ends),
        *[sum(q['length'] for q in L if q['kind'] == k and q['inside']) for k in ('kerb', 'edge', 'soft')])); return L


# ---------------------------------------------------------------- one ground: the paint on both sides of a border
def join(C, look, V, keep, B, T, W):
    """B, T = blend and tint rows of all face corners in the order of keep, W = share of snow behind B[:, 1] (nan where the material has no snow layer). Changes B and T"""
    import winter_mats as WM, ground_look as LK
    vi = np.array([i for _, k in keep for i in k]); cls = np.array([q.z for q, k in keep for _ in k]); key = np.array([q.cls for q, k in keep for _ in k]); n = len(V); P = np.array(V, float); co = cls == 'course'; has = ~np.isnan(W)
    def mean(A, m): s, c = np.zeros((n,) + A.shape[1:]), np.zeros(n); np.add.at(s, vi[m], A[m]); np.add.at(c, vi[m], 1); return s / np.maximum(c, 1).reshape((-1,) + (1,) * (A.ndim - 1)), c
    first = np.full(n, '', cls.dtype); first[vi[~co]] = cls[~co]; mixed = np.zeros(n, bool); mixed[vi[~co][cls[~co] != first[vi[~co]]]] = True                     # corners where the class changes
    hard = np.isin(cls, [c for c in HARD if c != 'course']); H, Sf = np.zeros(n, bool), np.zeros(n, bool); H[vi[hard]] = True; Sf[vi[np.isin(cls, SOFT)]] = True; edge = H & Sf; sh, c = mean(np.nan_to_num(W), has & ~co); at = lambda A: look.at(A, P[:, 0], P[:, 1])
    # boots and tracks open the white line over a road's edge, they do not draw the edge
    cross = np.maximum(.75 * np.exp(-(at(look.foot) / 38.0) ** 2), .40 * np.exp(-(np.maximum(0, np.abs(at(look.track) - 56) - 10) / 26.0) ** 2)); white = np.maximum(sh, 1.0 - .10 * np.clip(at(look.n3) * 2, 0, 1)); dry = look.snow and np.clip(at(look.snow.roof) + at(look.snow.warm_), 0, 1)
    out = np.where(edge, sh + (white - sh) * (1 - cross) * (1 - dry), sh)
    if co.any():                                                                              # a course takes the snow of the ground on both sides of it, a little less: its stones stand out
        from scipy.spatial import cKDTree
        g = np.nonzero(c > 0)[0]; t = cKDTree(P[g]); u = np.unique(vi[co]); d, j = t.query(P[u], k=4); w = 1 / (d + 4.0); out[u] = np.clip((out[g][j] * w).sum(1) / w.sum(1) * .93 - .05, 0, 1)
        B2 = mean(B, ~co)[0]; T2, c2 = mean(T, ~co); k = np.isin(vi, u) & co; mid = (B2[g][j] * w[..., None]).sum(1) / w.sum(1)[:, None]; mt = (T2[g][j] * w[..., None]).sum(1) / w.sum(1)[:, None]; r = np.zeros(n, int); r[u] = np.arange(len(u)); B[k, 2] = mid[r[vi[k]], 2] * .7; T[k, :3] = np.clip(.45 * T[k, :3] + .55 * mt[r[vi[k]], :3], .2, 1)
    rim = np.zeros(n, bool); rim[vi[cls == 'seam']] = True; mixed &= ~rim                                       # a strip of seams.py has the paint of its neighbours already: that stays
    m = has & (mixed[vi] | co); W = np.where(m, out[vi], W); wet, _ = mean(B[:, 2:3], ~co); tone, _ = mean(T, ~co); f = mixed[vi] & ~co; B[f, 2] = wet[vi[f], 0] * np.where(edge[vi[f]], .6, 1); T[f] = tone[vi[f]]
    for k in sorted(set(key[m])): q = m & (key == k); B[q, 1] = np.clip(WM.paint_for(k, W[q]), 0, 1)
    return int(mixed.sum()), int(edge.sum()), W
