"""solids.py: the last word on what a man runs into on mg_coldfront. skink52 walked through a snowman (1 Jan 2027): 3,069 of 4,163 static props stood at `solid 0`, among them everything the yards, feet, litter and shops passes
had called "small", and breaks.py hands that on (a prop that was not solid before keeps `interactExclude player` when it becomes one that breaks).

  settle(C)            makes solid what a man must expect to bump into, closes with a player clip what has no hull, and tells C.solid. Called by litter.build, the last pass before breaks.py turns props into things that break;
                       may be called again later (a second call looks only at what is new). Every builder after it must call it once more or place its things with solid='6'
  check(C, vmaps)      for checks.py: the finished file is read again and judged by the same rule: solid_props, solid_breaks, solid_hulls
Rule: as it stands, 18 u high or more and over 20 u wide in two directions (the height counts for thin things from 30 u), or a pole over 40 u; its foot under a man's chest. Left out: SOFT (plants, cloth, snow one wades through),
PART (a piece of something that is solid by itself), what hangs, what lies on a table. HELD: it would stand in a kept-clear place (spawn, door, tank lane): left as it was and named in the note, to be moved by its builder.
Sizes and hulls: facts(model), from our own .vmdl and .smd sources, else data/model_facts.json, else the install (tools/model_phys.mjs). AI-generated (Claude) for skink52. Calculated; the walk through the map tests it."""
import json, math, os, re, subprocess, tempfile
import numpy as np
import shapes as S

HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(os.path.dirname(HERE)); FACTS = ROOT + '/data/model_facts.json'
# one pushes through these; drifts are loose snow at the foot of walls: a hull there would be a step onto the wall
SOFT = re.compile(r'grass|weeds|reed|cattail|thistle|_ivy|cf_g_|cf_b_(hedge|fringe|end)|bramble|shrub|cf_f_drift|cf_f_spruce_far|straw|curtain|cloth|clothes|wash_|overall|banner|garland|poster|foliage/|kale|_news_|_salt_|_ash_|_sheets_|lights|wreath')
# pieces of something solid (glass, roof snow, details of a wagon), things of the script, what is carried or hangs
PART = re.compile(r'cf/glass/|cf/gunship|cf/cf_a|cf_tank|coldfront/bikes|/rider/|cf_flag|player/|weapons/|_glass|_details|cf_out_snow_|cf_wa_|houses/cf_house|coldfront/front/|cf_rail_coach|cf_shop_(win|name|b_|ad_|hang|hours|awning|menubox|collar|timetable|letterbox|cigarettes)|cf_adv_(line|star|sign|roof)|cf_br_(wall|heap|stump|g_)|_wire_|cable|wirelamp|fuse_box|punch_card|broom|shovel|bus_01_tire|cf_w_(car|roof|snow)|water_wheel|chainlink_fence_barbwire|radiator|cf_rail_brace|lamp_|ceiling|sky|painting|picture|cf_f_bills|track_straight|track_|candle|cf_out_basecross')
# models without a hull of their own that need one: a player clip of their box, shrunk by so much on every side
CLIP = {'models/props/de_inferno/hr_i/water_wheel/water_wheel.vmdl': 3.0, 'models/coldfront/green/cf_g_yew.vmdl': 7.0}          # a clipped yew is as dense as a wall
ALWAYS = re.compile(r'snowman|cf_out_base(hub|mill|rail)|cf_f_planks|cf_out_rebar|ladder|wheel_0[12]$|cf_out_rock|cf_yard_(bike|feeder|heap|playsign|shelterway|beans|bin)|busstop')
MAN, LOW, WIDE, POLE = 72.0, 18.0, 20.0, 40.0; KEPT = re.compile(r'deploy|spawn|door|tank (lane|park)|stair|flag pole', re.I); _F, _R = {}, []


def expects(size, foot=0.0):
    """must a man expect to bump into a thing of this size (x, y, z), its lowest point `foot` over the floor?"""
    x, y, z = size
    if foot > 50 or z < LOW - .5: return False
    return (min(x, y) > WIDE and max(x, y) > WIDE) or (max(x, y) > WIDE and z > 30) or (z > POLE and max(x, y) > 2.5)


# ---------------------------------------------------------------- what a model is like
def _roots():
    if not _R:
        import own_addon as OA
        for n, (folder, form, *_) in OA.SOURCES.items():
            if os.path.isdir(folder): _R.extend([(folder, '')] if form == 'addon' else [('%s/%s' % (folder, k), 'models/cf/gunship/%s/' % k if form == 'gunship' else '') for k in sorted(os.listdir(folder)) if os.path.isdir('%s/%s' % (folder, k))])
        if os.path.isdir(OA.OUT): _R.append((OA.OUT, ''))
    return _R


def _own(m):
    f = next((r + '/' + m[len(pre):] for r, pre in _roots() if m.startswith(pre) and os.path.exists(r + '/' + m[len(pre):])), None)
    if not f: return None
    t = open(f, encoding='utf8', errors='replace').read(); root = f[:-len(m)] if f.endswith(m) else os.path.dirname(f) + '/'; at = lambda q: next((p for p in (root + q, os.path.dirname(f) + '/' + q.split('/')[-1]) if os.path.exists(p)), None)
    def corners(p):
        P = []
        for l in open(p, encoding='utf8', errors='replace'):
            q = l.split()
            if len(q) >= 9:
                try: P.append((float(q[1]), float(q[2]), float(q[3])))
                except ValueError: pass
        return np.array(P).reshape(-1, 3)
    hull, mesh = [], []
    for k in re.split(r'_class = ', t):
        q = re.search(r'filename = "([^"]+\.(?:smd|dmx|fbx|obj))"', k); c = k.split('"')[1] if k.startswith('"') else ''
        if q: (hull if c.startswith('Physics') else mesh if c.startswith('RenderMesh') else []).append(q[1])
    boxes = len(re.findall(r'"PhysicsShape(?:Box|Capsule|Sphere|Cylinder)|"PhysicsHullFromRender|"PhysicsMeshFromRender', t)); M = [corners(at(q)) for q in mesh[:1] if q.endswith('.smd') and at(q)]; H = [corners(at(q)) for q in hull if q.endswith('.smd') and at(q)]; M = [q for q in M if len(q)]; H = [q for q in H if len(q)]
    if not M: return None
    turn = lambda P: np.stack([-P[:, 1], P[:, 0], P[:, 2]], 1); a = turn(M[0]); h = [turn(q) for q in H]      # a .smd's y is the model's x (create/modelio.py)
    return dict(lo=a.min(0).round(1).tolist(), hi=a.max(0).round(1).tolist(), hulls=len(h) + boxes, hlo=np.min([q.min(0) for q in h], 0).round(1).tolist() if h else None, hhi=np.max([q.max(0) for q in h], 0).round(1).tolist() if h else None)


def facts(m):
    """{lo, hi, hulls, hlo, hhi} of a model, or None"""
    m = m.lower()
    if not _F and os.path.exists(FACTS): _F.update({k: dict(v, old=1) for k, v in json.load(open(FACTS)).items()})
    q = _F.get(m)
    if q and not (q.get('old') and q.get('own')): return q
    o = _own(m) if m.startswith(('models/coldfront/', 'models/cf', 'models/player/gmod/cf', 'models/weapons/cf')) else None
    if o: _F[m] = dict(o, own=1); return _F[m]
    if q: q.pop('old', None); return q
    try: _F.update(read([m]))
    except Exception: _F[m] = None
    return _F.get(m)


def read(models):
    """the same from compiled models (install, or the addon's game folder)"""
    d = tempfile.mkdtemp(prefix='cf_phys_'); json.dump(list(models), open(d + '/l.json', 'w')); subprocess.run(['node', ROOT + '/tools/model_phys.mjs', d + '/l.json', d + '/o'], check=True, stdout=subprocess.DEVNULL, timeout=600); return digest(d + '/o')


def digest(folder):
    """index.json of tools/model_phys.mjs -> facts. A shape that a player passes does not count"""
    import sys
    sys.path.append(ROOT + '/tools'); import solid_audit as SA; I = json.load(open(folder + '/index.json')); out = {}
    for m, v in I.items():
        if 'error' in v: out[m] = None; continue
        q = json.load(open(folder + '/' + v['file'])); H = [h['v'] for k in 'HM' for h in q[k] if h['v'] and not SA.passes(v['attrs'][h['a']] if (h['a'] or 0) < len(v['attrs']) else None)]; P = np.array([p for h in H for p in h], float).reshape(-1, 3)
        out[m] = dict(lo=[round(x, 1) for x in v['lo']], hi=[round(x, 1) for x in v['hi']], hulls=len(H), hlo=P.min(0).round(1).tolist() if len(P) else None, hhi=P.max(0).round(1).tolist() if len(P) else None, **(dict(own=1) if v['own'] else {}))
    return out


# ---------------------------------------------------------------- the map
def rot(a):
    p, y, r = (math.radians(float(v)) for v in a); cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array(((cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy), (cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy), (-sp, sr * cp, cr * cp)))


def pose(f, at, ang, sc, hull=False):
    """(size along and across the thing as it stands, its height; footprint; bottom, top)"""
    lo, hi = np.array(f['hlo' if hull else 'lo'], float), np.array(f['hhi' if hull else 'hi'], float); c = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) * np.array(sc, float)
    w = c @ rot(ang).T; y = math.radians(float(ang[1])); u, v = w[:, 0] * math.cos(y) + w[:, 1] * math.sin(y), -w[:, 0] * math.sin(y) + w[:, 1] * math.cos(y); m = ((u.min() + u.max()) / 2, (v.min() + v.max()) / 2); L, W_ = float(np.ptp(u)), float(np.ptp(v))
    return (L, W_, float(np.ptp(w[:, 2]))), S.rect((at[0] + m[0] * math.cos(y) - m[1] * math.sin(y), at[1] + m[0] * math.sin(y) + m[1] * math.cos(y)), (max(L, 1), max(W_, 1)), float(ang[1])), at[2] + float(w[:, 2].min()), at[2] + float(w[:, 2].max())


def floor(C, x, y, z):
    """the floor a thing at this height stands on or hangs over"""
    best = C.surf(x, y); best = best if best < z + 12 else -1e9
    for p, f, _ in C.floors:
        h = f(x, y) if callable(f) else f
        if best < h < z + 12 and S.inside(x, y, p): best = h
    return best if best > -1e8 else z


def props(nodes, G):
    for e in nodes:
        if e.type != 'CMapEntity': continue
        try: q = G.props_of(e)
        except Exception: continue
        if q.get('model') and (q.get('classname') or '').startswith('prop_'): yield e, q


def judge(C, e, q):
    """None (nothing to say), or (model, size, footprint, bottom, top, facts) of a thing a man must expect to bump into"""
    m = q.get('model').lower(); n = m.split('/')[-1][:-5]
    if (SOFT.search(m) and m not in CLIP) or (PART.search(m) and not ALWAYS.search(n) and m not in CLIP): return None
    at = tuple(float(v) for v in e.get('origin'))
    if at[2] < -400:                                                                                              # the waiting rooms count, the store room does not; nothing closer to a man's place than he is wide
        w, low = min(((math.dist(at[:2], q[:2]), q[2]) for b in C.d['bases'].values() for q in b.get('lobby') or () if abs(q[2] - at[2]) < 160), default=(1e9, 0))
        if not 48 < w < 620: return None
    elif not S.inside(at[0], at[1], C.d['boundary']): return None
    f = facts(m)
    if not f or not any(f['hi'][k] - f['lo'][k] > .5 for k in range(3)): return None
    s, p, z0, z1 = pose(f, at, tuple(float(v) for v in e.get('angles')), tuple(float(v) for v in e.get('scales') or (1, 1, 1))); c = S.centre(p); foot = z0 - (floor(C, c[0], c[1], z0) if at[2] >= -400 else low)
    s = (s[0], s[1], min(s[2], (f['hi'][2] - f['lo'][2]) * float((e.get('scales') or (1, 1, 1))[2]) * 1.06)) if max(abs(float(e.get('angles')[k])) for k in (0, 2)) < 20 else s          # a long flat thing on a slope is not high
    return (m, s, p, z0, z1, f) if expects(s, foot) else None


def closes(C, p, z0, z1, c=8.0, man=16.5, wide=150, sure=440):
    """would a solid on this footprint cut a way? The ground round it in cells of 8 u, a man's width off everything that stops him: what hung together before must hang together after"""
    from scipy import ndimage as ndi
    b = S.bounds(p); xs, ys = np.arange(b[0] - wide, b[2] + wide + 1, c), np.arange(b[1] - wide, b[3] + wide + 1, c); X, Y = np.meshgrid(xs, ys); m = S.centre(p); g = floor(C, m[0], m[1], z0 + 4)
    def near(q):                                                  # within a man's half width of a convex polygon
        q = np.array(S.ccw(q), float); e = np.roll(q, -1, 0) - q; L = np.maximum(np.hypot(e[:, 0], e[:, 1]), 1e-6); d = np.stack([((X - a[0]) * v[1] - (Y - a[1]) * v[0]) / l for a, v, l in zip(q, e, L)]).max(0); inn = d < 0
        h = [np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / l ** 2, 0, 1) for a, v, l in zip(q, e, L)]; return inn | (np.min([np.hypot(X - a[0] - k * v[0], Y - a[1] - k * v[1]) for a, v, k in zip(q, e, h)], 0) < man)
    shut = np.zeros(X.shape, bool)
    for k in C._near(C._hash, (xs[0], ys[0], xs[-1], ys[-1])):
        q, a, t, _, kind = C.solids[k]
        if a < g + 70 and t > g + 19: shut |= near(q)
    L0, n0 = ndi.label(~shut); L1, n1 = ndi.label(~shut & ~near(p))
    for i in range(1, n0 + 1):
        k = np.unique(L1[(L0 == i) & (L1 > 0)]); rim = np.concatenate([L1[0], L1[-1], L1[:, 0], L1[:, -1]]); big = [v for v in k if (L1 == v).sum() >= 40 and (rim == v).sum() >= 5]          # a pocket behind it is no way
        if len(big) > 1: return True if wide >= sure else closes(C, p, z0, z1, c * 1.5, man, sure, sure)          # a short way round is as good: looked at again with more of the ground
    return False


def settle(C):
    if not getattr(C, 'own', False) or C.look != 'full': return {}
    import ctx as X, vmaplib
    n, held, hull, clip = {}, [], [], []; done = C.__dict__.setdefault('solid_done', set())
    for e, q in list(props(vmaplib.new_children, X.G)):
        if id(e) in done or (q.get('solid') != '0' and (q.get('model') or '').lower() not in CLIP) or q.get('classname') != 'prop_static': continue
        j = judge(C, e, q)
        if not j: continue
        m, s, p, z0, z1, f = j; k = m.split('/')[-1][:-5]; done.add(id(e)); why = next((C.keep[i][1] for i in C._near(C._khash, S.bounds(p)) if KEPT.search(C.keep[i][1]) and S.touch(p, C.keep[i][0])), None)
        why = None if re.search(r'cf_out_base(hub|mill|rail)', k) else why or ('a way it would close' if (f['hulls'] or m in CLIP) and closes(C, p, z0, z1) else None)
        if why: held.append('%s %d %d in %s' % (k, *S.centre(p), why)); continue
        if f['hulls'] and m not in CLIP:
            q.attr('solid')[2] = '6'; n[k] = n.get(k, 0) + 1; _, hp, a, b = pose(f, tuple(e.get('origin')), tuple(e.get('angles')), tuple(e.get('scales') or (1, 1, 1)), hull=bool(f['hlo'])); C.solid(hp, a, b, 'prop ' + k, 'detail'); lid(C, hp, b)
        elif m in CLIP: r = S.ccw(S.grow(p, -CLIP[m])); C.mesh(S.prism(r, z0, z1 - CLIP[m], 'clip'), 'clip', 'clip/prop/%s%d' % (k, len(clip))); C.solid(r, z0, z1, 'prop ' + k, 'clip'); clip.append(k)
        else: hull.append('%s %d %d' % (k, *S.centre(p)))
    clip += fronts(C); C.solids_made = dict(n); C.solid_held = held
    C.note('solids: %d props more stop a man (%s); %d clips (%s)' % (sum(n.values()), ', '.join('%s %d' % v for v in sorted(n.items(), key=lambda v: -v[1])), len(clip), ', '.join(clip[:12])))
    if held: C.note('solids: %d stand in a place that is kept clear and stay as they were: %s' % (len(held), '; '.join(held)))
    if hull: C.note('solids: %d have no hull and no clip: %s' % (len(hull), '; '.join(hull)))
    return n



def lid(C, p, z):
    """nobody stands on it: a player clip over a top that is 96 u or more over the ground (play_clips.tops has run before)"""
    if z - C.surf(*S.centre(p)) < 95: return
    b = S.bounds(p); p = S.ccw(list(p)) if min(b[2] - b[0], b[3] - b[1]) >= 8 else S.ngon(S.centre(p), 6, 8); n = C.__dict__.setdefault('solid_lids', []); n.append(1); C.mesh(S.prism(p, z, z + 260, 'clip'), 'clip', 'clip/prop/lid%d' % len(n)); C.clipped = getattr(C, 'clipped', []) + [(p, z, z + 260, 'prop')]


def build(C): settle(C)                                             # so that extras.PARTS can name it


def fronts(C):
    """what hangs on the houses and stands before them (town_front.py, one model a house) and the trim of the house kit (rubble in the burnt houses) have few hulls or none. Whatever of it stands out more than 12 u at a man's height, where
    nothing stops him, gets a clip of its own shape, down to the ground: benches, wood piles, hatches over the cellar, heaps"""
    out = []
    if C.__dict__.setdefault('solid_fronts', False): return out
    C.solid_fronts = True; import ctx as X, vmaplib, town_own as TO; from scipy.cluster.hierarchy import fcluster, linkage; r = np.random.default_rng(5); F = getattr(C, 'front', None); Q = [(h.name, h.K[0].m, h.q['yaw'], (*h.at, h.z)) for h in (F.H + F.L if F else ()) if h.K[0].m.P]
    M = dict(TO.state(C).get('models') or ()); n = len(Q)
    for e, q in props(vmaplib.new_children, X.G):
        k = q.get('model').split('/')[-1]
        if k.endswith('_trim.vmdl') and k[:-10] in M and M[k[:-10]]['trim'][0].P: Q.append((k[:-10], M[k[:-10]]['trim'][0], float(e.get('angles')[1]), tuple(e.get('origin'))))
    D = np.array([(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if a or b or c], float)
    for name, m, yaw, at in Q:
        V = mesh_of(m); y = math.radians(yaw); R = np.array(((math.cos(y), -math.sin(y), 0), (math.sin(y), math.cos(y), 0), (0, 0, 1))); T = (V.reshape(-1, 3) @ R.T + np.array(at, float)).reshape(-1, 3, 3); T = T[(T[:, :, 2].min(1) < at[2] + 130)]
        if not len(T): continue
        a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2; k = int(min(9000, a.sum() / 20)) + 8; i = r.choice(len(T), k, p=a / a.sum()); u, v = r.random(k), r.random(k); w = u + v > 1; u[w], v[w] = 1 - u[w], 1 - v[w]; P = T[i, 0] + (T[i, 1] - T[i, 0]) * u[:, None] + (T[i, 2] - T[i, 0]) * v[:, None]
        g = {}; z = np.array([g.setdefault((int(q[0] // 24), int(q[1] // 24)), floor(C, float(q[0]), float(q[1]), C.surf(float(q[0]), float(q[1])) + 8)) for q in P]); P = P[(P[:, 2] > z + 12) & (P[:, 2] < z + 74)]; P = np.array([q for q in P if not stopped(C, q)]).reshape(-1, 3)
        if len(P) < 10: continue
        L = fcluster(linkage(P, 'single'), 13, 'distance')
        for l in np.unique(L):
            q = P[L == l]; c = q[:, :2].mean(0); ev, E = np.linalg.eigh(np.cov(q[:, :2].T)) if len(q) > 9 else (None, None)
            if E is None: continue
            s = np.ptp(np.percentile((q[:, :2] - c) @ E, (3, 97), 0), axis=0); g0 = min(C.surf(*map(float, v[:2])) for v in q[:: max(1, len(q) // 12)]); top = float(np.percentile(q[:, 2], 97))
            if min(s) < 11 or max(s) < 20 or top - g0 < LOW + 4: continue
            q = q[q[:, 2] <= top]; p = q[np.unique((q @ (D / np.linalg.norm(D, axis=1, keepdims=True)).T).argmax(0))]; plan = hull2(p[:, :2]); why = next((C.keep[i][1] for i in C._near(C._khash, S.bounds(plan)) if KEPT.search(C.keep[i][1]) and S.touch(plan, C.keep[i][0])), None)
            if why or closes(C, plan, g0, top): C.__dict__.setdefault('solid_soft', []).append('%s %d %d: %s' % (name, *c, why or 'a way it would close')); continue
            W = np.concatenate([p, np.c_[plan, np.full(len(plan), g0 - 3)]]); v, f = hull3(W)
            if C.mesh((v, f, ['clip'] * len(f)), 'clip', 'clip/front/%s%d' % (name, len(out))) is not None: C.solid(plan, g0 - 3, top, 'front ' + name, 'clip'); out.append('%s %d %d' % (name, *c))
    C.note('solids: %d house models looked at, %d clips, left soft: %s' % (len(Q), len(out), '; '.join(getattr(C, 'solid_soft', ())) or 'none')); return out


def stopped(C, q):
    """is a man stopped at this point by what the generator counts as solid? The steps of an outer stair are counted down to the ground, but the stair is open below: what stands under it is not stopped by them"""
    x, y, z = map(float, q); return any(s[1] < z + .5 and s[2] > z - .5 and S.inside(x, y, S.grow(s[0], 5.0)) for k in C._near(C._hash, (x - 6, y - 6, x + 6, y + 6)) for s in (C.solids[k],) if not (str(s[3]).startswith('up_') and str(s[3]).endswith('stair')))


def hull2(p):
    from scipy.spatial import ConvexHull
    p = np.round(np.asarray(p, float), 2); return S.ccw([tuple(map(float, p[i])) for i in ConvexHull(p).vertices])


def hull3(p):
    """closed convex shape round points: corners and triangles that look outwards"""
    from scipy.spatial import ConvexHull
    p = np.round(np.asarray(p, float), 1); h = ConvexHull(p); ix = {int(k): i for i, k in enumerate(h.vertices)}; v = [tuple(map(float, p[k])) for k in h.vertices]; f = []
    for s, e in zip(h.simplices, h.equations):
        a, b, c = p[s]; f.append([ix[int(k)] for k in (s if np.cross(b - a, c - a) @ e[:3] > 0 else s[::-1])])
    return v, f


def mesh_of(m):
    """triangles of a kit mesh (models/houses/mesh.py: P = a list of polygons)"""
    T = [[q[0], q[i], q[i + 1]] for q in m.P for i in range(1, len(q) - 1)]; return np.array(T, float) if T else None


# ---------------------------------------------------------------- the check
def check(C, vmaps):
    import ctx as X, breaks
    d = X.dmx.DMX.load(vmaps[0]); bad, snow, brk, n, big = [], [0, 0], [], 0, {}; held = set(getattr(C, 'solid_held', ())); clips = [s for s in C.solids if s[4] == 'clip']
    for e, q in props(X.G.walk_nodes(X.G.world_of(d)), X.G):
        m = q.get('model').lower(); k = m.split('/')[-1][:-5]; cls = q.get('classname'); free = q.get('solid') == '0' or 'player' in (q.get('interactExclude') or '')
        if 'snowman' in k: snow[0] += 1; snow[1] += not free and bool((facts(m) or {}).get('hulls'))
        if cls != 'prop_static' and not (q.get('targetname') or '').startswith('cf_brk'): continue
        j = judge(C, e, q)
        if j:
            n += 1; c = S.centre(j[2])
            if (free or not j[5]['hulls']) and not any(s[1] < j[4] and s[2] > j[3] and S.touch(s[0], j[2]) for s in clips) and not any(h.startswith('%s %d %d ' % (k, *c)) for h in held): bad.append('%s %d %d' % (k, *c)) if cls == 'prop_static' else brk.append('%s %d %d' % (k, *c))
        f = facts(m) if not free and not PART.search(m) else None
        if f and f['hlo'] and k not in big:                        # a hull that stands off what one sees, box against box at a man's height
            o = [max(f['lo'][i] - f['hlo'][i], f['hhi'][i] - f['hi'][i]) * max(float(v) for v in e.get('scales') or (1,)) for i in (0, 1)]
            if max(o) > 8 and f['hlo'][2] < 70: big[k] = round(max(o))
    short = lambda q: '; '.join(q[:10]) + (' ... %d more' % (len(q) - 10) if len(q) > 10 else '')
    yield 'solid_props: a man cannot walk through what he sees', not bad, '%d of %d' % (n - len(bad), n), short(bad)
    yield 'solid_breaks: nor through things that break', not brk, '%d' % len(brk), short(brk)
    yield 'solid_snowmen', snow[0] == snow[1], '%d of %d' % (snow[1], snow[0]), ''
    yield 'solid_hulls: none stands over 8 u off its model', not big, len(big), short(['%s %d u' % v for v in big.items()])
    yield 'solid_held: in a kept-clear place, left soft', None if held else True, len(held), short(sorted(held))
