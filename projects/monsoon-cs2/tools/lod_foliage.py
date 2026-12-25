"""Far LODs for mg_monsoon's ground foliage, palms, vines and roots (round 8, 23 Dec 2026). AI-generated (Claude) for skink52.

usage: python lod_foliage.py [--out out/addon] [--src out/foliage_src] [--report out/foliage_lods.json] [--sheets dir] [--dry] [names...]
       python lod_foliage.py --check-compiled [game addon]      exit 1 when a wrapper the map would use has no .vmdl_c
       python lod_foliage.py --rescale --unit 7.2 [names...]    CS2 switches at another distance per threshold unit than 14.4 u: ONLY the thresholds of our steps
                                                                in the vmdls change, so every mesh stays at the distance it was made for (seconds, no rebuild)
       python lod_foliage.py --unit 7.2 [names...]              a rebuild for that unit: steps, pixels and picture test at the true distances. Without
                                                                --unit: the unit the report was last written with, else 14.4
       python lod_foliage.py --drop [--out ..]                  take our steps out again: own models get their old chain back, wrappers go
       run AFTER lod_decimate.py (step 1c), gmod_assets.py and lod_remesh.py (1e). MV_FOLIAGE_LODS=0: nothing is written, the map keeps the stock models.

What: more and earlier steps, on the SAME materials. Leaves are not decimated as a mesh: each leaf becomes 1-4 quads on its own piece of the
texture, or loses edges while nothing on it moves by more than a share of a pixel (fol_core.py); stems and vines become tubes (fol_wood.py); only
where a plant is many leaves smaller than a few pixels do some go, and the rest grow so that the covered area stays. A step is let in only by the
picture test in fol_view.py (GATE), against the step before it, at its switch distance.
  stock models (STOCK): the decompiled model with Valve's own LODs in front, ours behind, as models/mv/foliage_lod/<name>/<name>.vmdl: same
    vertex data, materials, skins and physics. mv_foliage_lod.py puts it in the map's place at the very end of the generation.
  our own models (OWN): <name>_fol1_lod3d.. meshes in the model's folder; the chain in its vmdl is made again from LOD0.
Sizes are in pixels at the switch: one pixel = distance / 720 u at 1080p, distance = threshold x unit (OVERHAUL_5_LODS.md). STEPS and TREE_STEPS are
thresholds for the unit 14.4 (864 - 3,744 u and 5,760 - 8,064 u): never double them for another unit, that makes meshes for twice the distance."""
import glob, json, os, re, shutil, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
TOOLS = os.environ.get('MV_TOOLS')
if TOOLS: sys.path.append(TOOLS)
import lod_banyan as LB, lod_remesh as LR, lod_decimate as LD
import fol_core as FC, fol_view as FV, fol_wood as FW
OUT = LB.OUT; PREFIX = 'models/mv/foliage_lod/'; STEPS = (60., 90., 130., 180., 260.); GAIN = .7; MOST = 3; MODES = ((True, True), (True, False), (False, False), (False, True))      # (cards or edges only, the covered area kept by cropping or by scaling the leaves); thresholds tried; a step must save 30 %; new steps per plant
_A = 'models/props/de_aztec/hr_aztec/aztec_foliage/'; _D = 'models/foliage/bushes/dogwood/'; _P = 'models/de_anubis/foliage/'; _I = 'models/cs_italy/foliage/'
STOCK = {m.split('/')[-1]: m + '.vmdl' for m in [_D + x for x in ('dogwood_adult_01', 'dogwood_adult_02', 'shrub_dogwood_juvenile_02', 'shrub_dogwood_mature_01', 'shrub_dogwood_mature_02')]
         + [_A + x for x in ('aztec_tropical_foliage_medium_01', 'aztec_tropical_foliage_medium_02', 'aztec_tropical_foliage_large_01', 'aztec_tropical_foliage_large_02', 'aztec_yucca_large_01',
                             'hr_aztec_banyan_medium_01_vines', 'hr_aztec_banyan_medium_02_vines', 'hr_aztec_banyan_medium_03_vines', 'hr_aztec_banyan_large_01_vines')]
         + [_P + x for x in ('palm_tree_small_01', 'palm_tree_small_03', 'palm_tree_01', 'palm_tree_02', 'palm_tree_03', 'palm_tree_04')] + [_I + 'taro/taro_leaf_plant_2', _I + 'generic/generic_leaf_plant_1', 'models/props/hr_massive/tree_root_1/tree_root_cluster_1']}
OWN = {'rs_elephant_grass_t21': 'ext/rs_elephant_grass', 'rs_elephant_grass_t17': 'ext/rs_elephant_grass', 'rs_ferns': 'ext/rs_ferns', 'rs_jungle_bush': 'ext/rs_jungle_bush', 'rs_nypa_palm': 'ext/rs_nypa_palm',
       'rs_jungle_tree': 'ext/rs_jungle_tree', 'rs_mangrove': 'ext/rs_mangrove', 'rubber_tree': 'rubber_tree', 'rubber_tree_b': 'rubber_tree_b', 'bamboo_clump': 'bamboo_clump', 'dead_tree': 'dead_tree'}
BANYAN = {'hr_aztec_banyan_' + x: 'foliage_banyan/hr_aztec_banyan_' + x for x in ('small_01', 'small_02', 'medium_01', 'medium_02', 'medium_03', 'large_01')}      # lod_remesh's chain gets one step more
TREES = dict(BANYAN, rs_bamboo_bundle='ext/rs_bamboo_bundle'); TREE_STEPS = (400., 480., 560.)       # 5,760 / 6,912 / 8,064 u: one new step at most
OWN.update(TREES)
# the gate, against the step before, worst of the 12 views: changed pixels % (worst and mean; jungle
# behind, then bright sky behind), coverage % (and its mean), mean colour of 255, bright pixels %
REF = dict(cover=8., cover_mean=2., colour=7., sky=24.)       # and against what is drawn there today (stock plants: Valve's LOD; our own: LOD0), so that small steps do not add up
GATE = dict(changed=5., changed_mean=1.5, sky=18., sky_mean=12., cover=5., cover_mean=2., colour=6., bright=.5)
# candidates: leaf and wood tolerance in pixels; share of the leaves kept (CLUTTER only)
WOOD_MAX = {'tree_root_cluster_1': .5, 'rubber_tree': .6, 'rubber_tree_b': .6, 'dead_tree': .6}       # bare wood shows every bend: tighter than the gate asks (looked at, 23 Dec)
LEAF = ((2.6, 1.4), (2., 1.), (1.5, 1.), (1.2, .6), (1., .6), (.8, .6), (.65, .4), (.5, .4), (.35, .4)); KEEP = (1., .7, .5, .35)
# Bushes whose own LOD1 is another arrangement of leaves (skink52, 24 Dec 2026: "the type of bushes (both) ... do have noticeable pops ... lookig down from raised
# door of temple": dogwood_adult_01 and shrub_dogwood_mature_01). Measured with create/lod_gate.py: Valve's switch at 50 scores 16 where 1 passes, and still 9 at 160. For
# these Valve's later meshes are left out: every step is cut from LOD0 and held against it, and switches SOLO_LATE x further out than the gate asks
SOLO = ('dogwood_adult_01', 'dogwood_adult_02', 'shrub_dogwood_juvenile_02', 'shrub_dogwood_mature_01', 'shrub_dogwood_mature_02'); SOLO_STEPS = (50., 75., 110., 160., 240.); SOLO_LATE = 1.4
CLUTTER = re.compile('dogwood|banyan_(small|medium|large)_0\\d$|bamboo_bundle')            # plants that may lose leaves (many small ones)


# ================================================================ reading
def decompile(m, src):
    n = m.split('/')[-1][:-5]; d = os.path.join(src, n)
    if not glob.glob(d + '/**/' + n + '.vmdl', recursive=True): cli(m + '_c', d + '/')
    v = glob.glob(d + '/**/' + n + '.vmdl', recursive=True)
    if not v: raise SystemExit('decompile failed: ' + m)
    return v[0]


def cli(f, o):
    if not LB.CLI: raise SystemExit('Source2Viewer-CLI.exe not found under C:/source2/apps/s2v_cli_*')
    os.makedirs(o, exist_ok=True); subprocess.run([LB.CLI[-1], '-i', LB.PAK, '-f', f, '-d', '-o', o], capture_output=True)


def chain(vm):
    """[(threshold, mesh name)] of a vmdl, one (0, the mesh) when it has no groups"""
    i = vm.find('"LODGroupList"'); r = []
    for b in re.split(r'_class = "LODGroup"\n', vm[i:])[1:] if i >= 0 else []:
        t = re.search(r'switch_threshold = ([\d.]+)', b); n = re.search(r'mesh_name = "([^"]+)"', b)
        if t and n: r.append((float(t.group(1)), n.group(1)))
    return sorted(r) or [(0., re.search(r'_class = "RenderMeshFile"\s*name = "([^"]+)"', vm).group(1))]


def files(vm): return dict(re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]+)"\s*filename = "([^"]+)"', vm))


def load(n, a):
    """-> dict(kind, dir, vm, lods=[(threshold, name, V, sets, file)], mats)"""
    if n in STOCK:
        p = decompile(STOCK[n], a['src']); vm = open(p, encoding='utf-8').read(); fl = files(vm); d = os.path.dirname(p); L = []
        for t, m in chain(vm): f = os.path.join(d, os.path.basename(fl[m])); V, S = LB.read_mesh(f)[2:]; L.append((t, m, V, S, f))
        mats = {}
        for m in sorted({s['mat'] for l in L for s in l[3]}):
            r = os.path.join(a['src'], '_mat')
            if not os.path.exists(os.path.join(r, m)): cli(m + '_c', r + '/')
            mats[m] = FV.material(os.path.join(r, m), [r], m)
        if n in SOLO: L = L[:1]
        return dict(name=n, kind='stock', dir=d, vm=vm, lods=L, mats=mats)
    d = os.path.join(a['addon'], 'models/mv', OWN[n]); vm = open(os.path.join(d, n + '.vmdl'), encoding='utf-8').read().replace('\r\n', '\n'); fl = files(vm); L = []
    if n in BANYAN:
        for t, m in chain(vm): f = os.path.join(a['addon'], fl[m]); V, S = LB.read_mesh(f)[2:]; L.append((t, m, V, S, f))
        mats = {}
        for m in sorted({s['mat'] for l in L for s in l[3]}):
            r = os.path.join(a['src'], '_mat')
            if not os.path.exists(os.path.join(r, m)): cli(m + '_c', r + '/')
            mats[m] = FV.material(os.path.join(r, m), [r], m)
        return dict(name=n, kind='copy', dir=d, vm=vm, lods=L, mats=mats)
    for t, m in chain(vm): V, S, head = smd(os.path.join(a['addon'], fl[m])); L.append((t, m, V, S, os.path.join(a['addon'], fl[m])))
    rm = {x[:-5] if x.endswith('.vmat') else x: y for x, y in re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', vm)}; mats = {}
    for s in {s['mat'] for l in L for s in l[3]}: vm_ = rm[s[:-5] if s.endswith('.vmat') else s]; mats[s] = FV.material(os.path.join(a['addon'], vm_), [a['addon']], vm_)
    return dict(name=n, kind='own', dir=d, vm=vm, lods=L, mats=mats, head=head)


def smd(p):
    M, head = LR.read_smd(p); V = {}; S = []; b = 0
    for m, (v, f) in M.items(): V = {k: np.concatenate([V[k], v[k]]) if V else v[k] for k in v}; S.append(dict(mat=m, F=f + b)); b += len(v['position$0'])
    return V, S, head


tris = lambda S: int(sum(len(s['F']) for s in S))


# ================================================================ building
class Plant:
    def __init__(self, V, sets, mats, cards):
        self.V, self.sets, self.R, self.W = V, sets, {}, {}
        for i, s in enumerate(sets):
            im, ref = mats[s['mat']]; own = LR.own(V, s['F']); leafy = ref is not None
            # alpha-tested faces are leaves; a tube on a leaf atlas (vines) counts as wood: a closed shell of many faces
            c = FC.charts(np.unique(np.round(np.c_[own[0]['position$0'][:, :3], own[0]['texcoord$0'][:, :2]], 3), axis=0, return_inverse=True)[1].ravel()[own[1]], len(own[0]['position$0'])); big = np.zeros(len(own[1]), bool)
            if leafy and cards != 'all':
                for k in range(c.max() + 1):
                    f = own[1][c == k]
                    q = own[0]['position$0'][f][:, :, :3]; m = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
                    if len(f) >= 20 and np.linalg.norm(m.sum(0)) < .35 * np.linalg.norm(m, axis=1).sum(): big[c == k] = True          # faces look every way
            elif not leafy: big[:] = True
            self.R[i] = FC.Reducer(*LR.own(*[own[0], own[1][~big]]), np.array(im[0].getchannel('A')) if leafy else None, ref or .5) if (~big).any() else None
            self.W[i] = LR.own(own[0], own[1][big]) if big.any() else None
        self.mem = {}

    def ladder(self, tols):
        for q in self.R.values():
            if q: q.ladder(tols)

    def parts(self, i, px, l, w, cards=True):
        k = (i, px, l, w, cards)
        if k not in self.mem:
            q = self.R[i].all(round(l * px, 4), cards=cards) if self.R[i] else []
            if (i, px, w) not in self.mem: self.mem[i, px, w] = FW.wood(*self.W[i], px, w) if self.W[i] else None
            self.mem[k] = (q, self.mem[i, px, w])
        return self.mem[k]

    def build(self, px, l, w, keep=1., grow=1., seed=1, cards=True, crop=True):
        V = []; S = []; b = 0
        for i, s in enumerate(self.sets):
            q, wd = self.parts(i, px, l, w, cards); q = list(q)
            if keep < 1 and len(q) > 8:
                R = self.R[i]; cen = np.array([o['position$0'][:, :3].mean(0) for o, _ in q]); A = np.array([x[3] for x in R.info]); r = np.random.default_rng(seed); out = []; g0 = FC.groups(cen, np.sqrt(A), 1 / keep if False else int(round(1 / keep)) if keep <= .5 else 3, seed)
                for g in g0:
                    n = max(1, int(round(len(g) * keep))) if len(g) > 1 else 1; j = r.choice(g, n, replace=False, p=A[g] / A[g].sum()); f = np.sqrt(A[g].sum() / A[j].sum()) * grow; out += [FC.grown(*q[x], f if len(g) > n else 1., (x, round(l * px, 4), cards) in R.isst, False) for x in j]
                q = out
            elif grow != 1: q = [FC.grown(*x, grow, (j, round(l * px, 4), cards) in self.R[i].isst, crop) for j, x in enumerate(q)]
            if wd is not None: q = q + [FW.swell(*wd, grow ** 2) if not q else wd]
            v, f = FC.join(q); V.append(v); S.append(dict(s, F=f + b)); b += len(v['position$0'])
        return {k: np.concatenate([v[k] for v in V]) for k in V[0]}, S


def score(w, wr, lg, lr): return float(max([abs(w[k]) / v for k, v in lg.items()] + [abs(wr[k]) / v for k, v in lr.items()]))


def limits(n): s = 1.6 if 'vines' in n else 1.3 if n in TREES else 1.; return {k: v * (s if k.startswith('sky') else 1.) for k, v in GATE.items()}, {k: v * (s if k.startswith('sky') else 1.) for k, v in REF.items()}      # the drapes hang inside a banyan's crown: never sky behind; the trees' one step comes past
# 5,700 u, where the map's fog takes a quarter of every difference


def work(n, a, log=print):
    M = load(n, a); G = FV.View(M['mats']); L = M['lods']; t0 = time.time(); far = n in TREES; thin = bool(CLUTTER.search(n)); src = [] if thin and len(L) > 1 else [('lod0', Plant(L[0][2], L[0][3], M['mats'], None))]
    if (M['kind'] == 'stock' or far) and len(L) > 1: src.append((L[-1][1], Plant(L[-1][2], L[-1][3], M['mats'], None)))
    out = [dict(t=l[0], name=l[1], tris=tris(l[3]), V=l[2], S=l[3], g=dict(G.mesh(l[2], l[3]), keep=True), old=True) for l in (L if M['kind'] == 'stock' or far else L[:1])]; olds = list(out); alts = []
    old = [(l[0], tris(l[3])) for l in L]; rep = dict(model=(PREFIX + '%s/%s.vmdl' % (n, n)) if M['kind'] == 'stock' else 'models/mv/%s/%s.vmdl' % (OWN[n], n), stock=STOCK.get(n), old=old, steps=[]); g0 = out[0]['g']
    U = a.get('unit') or FV.K; PT = FV.PX / U; ts = a.get('steps') or [round(t * FV.K / U, 1) for t in (TREE_STEPS if far else SOLO_STEPS if n in SOLO else STEPS)]; rep['unit'] = U; most = 1 if far else 4 if n in SOLO else MOST; lg, lr = limits(n)
    for _, pl in src: pl.ladder([round(l * (t / PT), 4) for l, _ in LEAF for t in ts])
    for t in ts:
        if sum(not x['old'] for x in out) >= most: break
        before = [x for x in out if x['t'] < t - 1e-6][-1]; now = [x for x in out if x['t'] <= t + 1e-6][-1]; d = t * U; px = t / PT; best = None; tried = []; ref = G.compare(before['g'], now['g'], d) if now is not before else None; today = [x for x in olds if x['t'] <= t + 1e-6][-1]
        cap = WOOD_MAX.get(n, 9.)

        def trial(pl, sn, lt, wt, keep, cards, crop):
            bs = None
            g1 = 1.
            for sd in range(1, 6) if keep < 1 else (1,):
                grow = g1; V, S = pl.build(px, lt, wt, keep, grow, sd, cards, crop)
                lo_, hi_ = np.log(.5), np.log(1.35); x0 = c0 = None; x = np.log(grow)
                for _ in range(7 if sd == 1 else 3):                                # the leaves' size: the covered area stays (secant, kept inside a bracket)
                    c = FV.worst(G.compare(today['g'], G.mesh(V, S), d))['cover_mean']
                    if abs(c) < .3 or hi_ - lo_ < .004: break
                    if c > 0: hi_ = x
                    else: lo_ = x
                    y = np.log(max(1 + c / 100, .05)); k_ = (y - c0) / (x - x0) if x0 is not None and abs(x - x0) > 1e-4 else 1.6; x0, c0 = x, y; x1 = x - y / (k_ if k_ > .4 else 1.6); x = x1 if lo_ < x1 < hi_ else (lo_ + hi_) / 2; grow = float(np.exp(x)); V, S = pl.build(px, lt, wt, keep, grow, sd, cards, crop)
                g1 = grow; g = G.mesh(V, S); w = FV.worst(G.compare(before['g'], g, d)); wr = FV.worst(G.compare(today['g'], g, d)) if today is not before else w; hits = [(abs(w[k]) / v, k) for k, v in lg.items()] + [(abs(wr[k]) / v, 'ref ' + k) for k, v in lr.items()]; sc_ = max(hits)[0]
                if bs is None or sc_ < bs['score']: bs = dict(score=sc_, why=max(hits)[1], wr=wr, t=t, tris=tris(S), V=V, S=S, g=g, w=w, how=(sn, lt, wt, keep, round(grow, 3), sd, ('cards' if cards else 'edges only') + (' crop' if crop else ' scale')))
            alts.append({k: v for k, v in bs.items() if k != 'g'}); tried.append((bs['tris'], round(float(bs['score']), 2), bs['why'], bs['how'][:4] + bs['how'][6:])); return bs
        for keep in KEEP if CLUTTER.search(n) else (1.,):
            for (sn, pl), (cards, crop) in [(x, y) for x in src for y in (MODES if keep == 1 else MODES[1:2])]:
                lo, hi = -1, len(LEAF) if keep == 1 else 6                                    # LEAF runs from the fewest triangles to the most: the first that passes
                while hi - lo > 1:
                    m = (lo + hi) // 2; lt, wt = LEAF[m][0], min(LEAF[m][1], cap); k = tris(pl.build(px, lt, wt, keep, cards=cards)[1])
                    if k > GAIN * before['tris']: hi = m; continue            # too many: only fewer can help
                    if best and k >= best['tris']: hi = m; continue
                    bs = trial(pl, sn, lt, wt, keep, cards, crop)
                    if bs['score'] <= 1: hi = m; best = bs if best is None or bs['tris'] < best['tris'] else best
                    else: lo = m
        walk = FV.worst(G.walk(before['g'], d)); s = dict(t=t, before=before['tris'], walk=walk, tried=tried)
        if ref: s['stock_switch'] = dict(tris=now['tris'], w=FV.worst(ref))
        if best is None: log('%-34s t %3g: %d, no step passes; nearest %s' % (n, t, before['tris'], sorted(tried, key=lambda x: x[1])[:3])); rep['steps'].append(s); continue
        best['g'] = dict(G.mesh(best['V'], best['S']), keep=True); best.update(w0=best['wr'], name=own_tag(n, 1 + sum(not x.get('old') for x in out)), old=False)
        w = best['w']; s.update(tris=best['tris'], how=best['how'], w=w, w0=best['w0'], name=best['name'])
        if best['tris'] >= .95 * now['tris'] and now is not before: log('%-34s t %3g: ours %d, the present step has %d: left' % (n, t, best['tris'], now['tris'])); s['result'] = 'left'; rep['steps'].append(s); continue
        out = [x for x in out if not (x['t'] >= t - 1e-6 and x['tris'] >= .95 * best['tris'])] + [best]; out.sort(key=lambda x: x['t'])
        log('%-34s t %3g: %5d -> %4d %s  changed %.1f / %.1f %%, on sky %.1f / %.1f %%, cover %+.1f (mean %+.1f) %%, colour %.1f, bright %.2f | against today: changed %.1f, sky %.1f, cover %+.1f, colour %.1f' % (n, t, before['tris'], best['tris'],
            '%s leaf %g wood %g keep %g grow %g' % best['how'][:5], w['changed'], w['changed_mean'], w['sky'], w['sky_mean'], w['cover'], w['cover_mean'], w['colour'], w['bright'], best['w0']['changed'], best['w0']['sky'], best['w0']['cover'], best['w0']['colour']))
        rep['steps'].append(s)
        if a.get('sheets'): sheet(os.path.join(a['sheets'], '%s_t%g.png' % (n, t)), G, out[0]['g'], before, best, d)
    if M['kind'] == 'own' and not far:                                      # no distance may cost more than today: an old step stays where it draws less
        for l in L[1:]:
            now = [x for x in out if x['t'] <= l[0] + 1e-6][-1]
            if any(x['t'] > l[0] and x['tris'] <= tris(l[3]) and not x['old'] and x['t'] < 1.25 * l[0] for x in out): continue
            if tris(l[3]) < .95 * now['tris']:
                g = G.mesh(l[2], l[3]); w = FV.worst(G.compare(now['g'], g, l[0] * U)); wo = FV.worst(G.compare(g0, g, l[0] * U)); sc = score(w, wo, lg, lr); best = None
                for b in alts:                                  # none of ours passed there, but one may still be a smaller change than today's step
                    if b['tris'] <= 1.05 * tris(l[3]) and 1.1 * l[0] >= b['t'] >= .7 * l[0] and b['t'] > now['t']:
                        d = max(b['t'], l[0]) * U; b['g'] = G.mesh(b['V'], b['S']); wb = FV.worst(G.compare(now['g'], b['g'], d)); wq = FV.worst(G.compare(g0, b['g'], d)); s_ = score(wb, wq, lg, lr)
                        if s_ < sc and wb['colour'] < 8 and (best is None or s_ < best[0]): best = (s_, b, wb, wq)
                if best:
                    s_, b, wb, wq = best; b.update(t=max(b['t'], l[0]), name=own_tag(n, 1 + sum(not x.get('old') for x in out)), old=False, w=wb, w0=wq); out = [x for x in out if x['t'] < b['t']] + [b] + [x for x in out if x['t'] > b['t'] and x['tris'] < .95 * b['tris']]
                    rep['steps'].append(dict(t=b['t'], tris=b['tris'], name=b['name'], how=b['how'], result='under the gate (%.1f x), but a smaller change than the old step (%.1f x)' % (s_, sc), w=wb, w0=wq)); log('%-34s t %3g: %5d -> %4d %s: does not pass (%.1f x) but changes less than the old step (%.1f x): changed %.1f, on sky %.1f, cover %+.1f, against LOD0 cover %+.1f' % (n, b['t'], now['tris'], b['tris'], b['how'][6], s_, sc, wb['changed'], wb['sky'], wb['cover'], wq['cover'])); continue
                out = [x for x in out if x['t'] < l[0]] + [dict(t=l[0], name=l[1], tris=tris(l[3]), V=l[2], S=l[3], g=g, old=True)] + [x for x in out if x['t'] > l[0] and x['tris'] < .95 * tris(l[3])]
                rep['steps'].append(dict(t=l[0], tris=tris(l[3]), name=l[1], result='the old step stays', w=w, w0=wo)); log('%-34s t %3g: the old step stays (%d): changed %.1f, on sky %.1f, cover %+.1f, against LOD0 cover %+.1f' % (n, l[0], tris(l[3]), w['changed'], w['sky'], w['cover'], wo['cover']))
    out = [x for i, x in enumerate(out) if i in (0, len(out) - 1) or out[i + 1]['t'] >= 1.25 * x['t'] or M['kind'] == 'stock']      # two steps that close: the later one
    if n in SOLO:
        for x in out: x['t'] = round(x['t'] * SOLO_LATE, 1)
        for x in rep['steps']: x['gate_t'] = x['t']; x['t'] = round(x['t'] * SOLO_LATE, 1)
    rep['new'] = [(x['t'], x['tris'], x['name']) for x in out]; rep['seconds'] = round(time.time() - t0, 1); M['out'] = out; M['rep'] = rep; return M


def sheet(p, G, g0, before, new, d):
    """per view (4 level, 2 from above): the step before, the new step, LOD0, difference x 3; every pixel 3 x 3"""
    from PIL import Image, ImageDraw
    rows = []; C, R = G.frame(before['g'])
    for q in FV.LEVEL[::2] + FV.AIR[::2]: a, b, z = [G.shot(m, C, R, d, *q)[0] for m in (before['g'], new['g'], g0)]; rows.append(np.concatenate([a, b, z, np.clip(np.abs(a - b) * 3, 0, 255)], 1))
    h = len(rows); im = np.concatenate([np.concatenate(rows[:h // 2], 0), np.concatenate(rows[h // 2:], 0)], 1).clip(0, 255).astype('u1'); k = 3 if im.shape[1] < 700 else 2 if im.shape[1] < 1100 else 1
    im = Image.fromarray(im).resize((im.shape[1] * k, im.shape[0] * k), Image.NEAREST); ImageDraw.Draw(im).text((4, 2), 'before %d | new %d | LOD0 | diff x3   at %d u' % (before['tris'], new['tris'], d), fill=(0, 0, 0)); os.makedirs(os.path.dirname(p), exist_ok=True); im.save(p)


# ================================================================ writing
def own_tag(n, k): return '%s_fol%d_lod3d' % (n, k)      # hull_fit and mv_mesh_audit know a far LOD of ours by _lod3d


def vmdl_stock(M):
    """our LODs behind Valve's in the decompiled model: every other node (skins, physics, markup) stays as it is"""
    n = M['name']; rel = PREFIX + n; vm = M['vm']; fl = files(vm); ch = [(x['t'], x['name']) for x in M['out']]; new = {x['name'] for x in M['out'] if not x['old']}
    pic = dict(fl); base = lambda f: os.path.basename(f)
    rmf = ''.join('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "RenderMeshFile"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tfilename = "%s/%s"\n\t\t\t\t\t\timport_scale = 1.0\n\t\t\t\t\t},\n' % (m, rel, m + '.dmx' if m in new else base(pic[m])) for _, m in ch)
    grp = ''.join('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "LODGroup"\n\t\t\t\t\t\tmesh_references =\n\t\t\t\t\t\t[\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tmesh_name = "%s"\n\t\t\t\t\t\t\t\tcopy_and_simplify = false\n\t\t\t\t\t\t\t},\n\t\t\t\t\t\t]\n\t\t\t\t\t\tswitch_threshold = %.1f\n\t\t\t\t\t},\n' % (m, t) for t, m in ch)
    lst = lambda c, b: '\t\t\t{\n\t\t\t\t_class = "%s"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t},\n' % (c, b)
    vm = re.sub(r'[ \t]+\n', '\n', vm.replace('\r\n', '\n')); blk = lambda c: re.compile(r'\t\t\t\{\n\t\t\t\t_class = "%s"\n.*?\n\t\t\t\},\n' % c, re.S)
    assert blk('RenderMeshList').search(vm), 'no RenderMeshList in ' + n
    vm = blk('LODGroupList').sub('', vm); vm = blk('RenderMeshList').sub(lambda m: lst('RenderMeshList', rmf) + lst('LODGroupList', grp), vm, count=1)
    for f in set(re.findall(r'filename = "([^"]+)"', vm)): vm = vm.replace('"%s"' % f, '"%s/%s"' % (rel, base(f)))          # the physics meshes come along
    if 'model_archetype' not in vm:
        i = vm.rindex('\n\t}\n}'); vm = vm[:i] + '\n\t\tmodel_archetype = "static_prop_model"\n\t\tprimary_associated_entity = "prop_static"\n\t\tanim_graph_name = ""\n\t\tbase_model_name = ""' + vm[i:]
    return vm


def write(M, addon):
    n = M['name']; new = [x for x in M['out'] if not x['old']]
    if not new: return []
    if M['kind'] == 'stock':
        d = os.path.join(addon, PREFIX, n); os.makedirs(d, exist_ok=True); done = []; use = {os.path.basename(f) for f in re.findall(r'filename = "([^"]+)"', M['vm'])}; keep = {x['name'] for x in M['out'] if x['old']}; fl = files(M['vm'])
        drop = {os.path.basename(f) for m, f in fl.items() if m not in keep}
        for f in os.listdir(d): os.remove(os.path.join(d, f))
        for f in sorted(use - drop): shutil.copyfile(os.path.join(M['dir'], f), os.path.join(d, f)); done.append(f)
        for x in new:
            src = next(l for l in M['lods'] if l[1] == (x['how'][0] if x['how'][0] != 'lod0' else M['lods'][0][1])); D, vd, V0, s2 = LB.read_mesh(src[4]); assert set(vd.get('vertexFormat') or V0) <= set(x['V']), 'vertex streams of %s: %s' % (n, vd.get('vertexFormat'))
            assert [s['mat'] for s in s2] == [s['mat'] for s in x['S']]
            for a, b in zip(s2, x['S']): a['F'] = b['F']
            LB.write_mesh(D, vd, x['V'], s2, os.path.join(d, x['name'] + '.dmx')); done.append(x['name'] + '.dmx')
        open(os.path.join(d, n + '.vmdl'), 'w', newline='\n', encoding='utf-8').write(vmdl_stock(M)); return [PREFIX + n + '/' + f for f in done + [n + '.vmdl']]
    if M['kind'] == 'copy':                                    # a banyan copy: one mesh more, the vmdl as lod_remesh writes it
        rel = 'models/mv/' + OWN[n]; d = os.path.join(addon, rel); os.makedirs(d, exist_ok=True); vm = M['vm']; ph = re.search(r'PhysicsMeshFile"\s*filename = "[^"]*/([^"/]+)"\s*parent_bone = ""\s*surface_prop = "([^"]*)"', vm)
        if not os.path.exists(os.path.join(d, n + '.vmdl.bak_fol')): open(os.path.join(d, n + '.vmdl.bak_fol'), 'w', newline='\n', encoding='utf-8').write(vm)
        for x in new:
            D, vd, V0, s2 = LB.read_mesh(M['lods'][-1][4])
            for a, b in zip(s2, x['S']): a['F'] = b['F']
            LB.write_mesh(D, vd, x['V'], s2, os.path.join(d, x['name'] + '.dmx'))
        open(os.path.join(d, n + '.vmdl'), 'w', newline='\n', encoding='utf-8').write(LB.vmdl_text(n, rel, [(x['name'], x['t']) for x in M['out']], (ph.group(1), ph.group(2)) if ph else None, LB.material_groups(vm))); return [rel + '/' + x['name'] + '.dmx' for x in new] + [rel + '/' + n + '.vmdl']
    rel = 'models/mv/' + OWN[n]; d = os.path.join(addon, rel); os.makedirs(d, exist_ok=True); vp = os.path.join(d, n + '.vmdl'); bk = vp + '.bak_fol'
    if not os.path.exists(bk): open(bk, 'w', newline='\n', encoding='utf-8').write(M['vm'])
    for x in new: LR.write_smd(os.path.join(d, x['name'] + '.smd'), M['head'], x['V'], x['S'])
    open(vp, 'w', newline='\n', encoding='utf-8').write(LD.vmdl_rewrite(M['vm'], n, rel, [x['name'] for x in M['out']], [x['t'] for x in M['out']])); return [rel + '/' + x['name'] + '.smd' for x in new] + [rel + '/' + n + '.vmdl']


def drop(addon):
    for n in STOCK: shutil.rmtree(os.path.join(addon, PREFIX, n), ignore_errors=True)
    for n, r in OWN.items():
        vp = os.path.join(addon, 'models/mv', r, n + '.vmdl')
        if os.path.exists(vp + '.bak_fol'): os.replace(vp + '.bak_fol', vp); [os.remove(f) for f in glob.glob(vp[:-5] + '_fol?_lod3d.*')]; print('put back', vp)


def retime(vm, t):
    """vmdl text with the thresholds t = {mesh name: threshold}; every other byte stays"""
    return re.sub(r'(mesh_name = "([^"]+)"[^\]]*\]\s*switch_threshold = )[\d.]+', lambda m: m.group(1) + '%.1f' % t[m.group(2)] if m.group(2) in t else m.group(0), vm)


def rescale(addon, rp, unit, names=None, say=True):
    """our steps' thresholds for another unit, from the distances they were built for (kept in the report as `built`): any order, any number of times"""
    R = json.load(open(rp)); bad = []; done = []; mine = lambda x: re.search(r'_fol\d_lod3d$', x[2])
    for n, r in R.items():
        p = os.path.join(addon, r['model'])
        if (names and n not in names) or not any(map(mine, r['new'])): continue
        b = r.get('built') or dict(unit=r.get('unit', FV.K), t={x[2]: x[0] for x in r['new'] if mine(x)}); t = {k: round(v * b['unit'] / unit, 1) for k, v in b['t'].items()}; new = [[t.get(x[2], x[0]), *x[1:]] for x in r['new']]
        vm = open(p, encoding='utf-8', newline='').read() if os.path.exists(p) else ''; have = chain(vm.replace('\r\n', '\n')) if vm else []
        if [m for _, m in have] != [x[2] for x in r['new']]: bad.append('%s: the vmdl is not the one in the report' % n); continue
        if any(x[0] >= y[0] for x, y in zip(new, new[1:])): bad.append('%s: our first step would come before an older one' % n); continue
        out = retime(vm, t)
        if [(q, m) for q, m in chain(out.replace('\r\n', '\n'))] != [(round(x[0], 1), x[2]) for x in new]: bad.append('%s: thresholds not written as planned' % n); continue
        if out != vm: open(p + '.tmp', 'w', encoding='utf-8', newline='').write(out); os.replace(p + '.tmp', p); done.append(r['model'])
        r.update(built=b, unit=unit, new=new); print('%-34s %s' % (n, ' '.join('%d@%g' % (x[1], x[0]) for x in new)))
    json.dump(R, open(rp + '.tmp', 'w'), indent=1); os.replace(rp + '.tmp', rp)
    for b in bad: print('LEFT ALONE', b)
    print('unit %g: %d vmdls changed, no mesh touched%s' % (unit, len(done), '. Compile these models, then the map (its merged props carry their own switches):' if done and say else '')); say and [print('  ' + m) for m in done]; return 1 if bad else 0


def register(props, reps):
    """out/props.json: a wrapper has the stock model's bounds (placer.Bounds reads models/mv/* from here)"""
    import mv_stock as S
    pj = json.load(open(props)) if os.path.exists(props) else {}; T, _ = S.bounds_table(props)
    for n, r in reps.items():
        if r.get('stock'): lo, hi = T.get(r['stock']) or r['bounds']; pj[n] = dict(model=r['model'], tris=[x[1] for x in r['new']], mins=list(lo), maxs=list(hi))
        elif n in pj: pj[n]['tris'] = [x[1] for x in r['new']]
    tmp = props + '.tmp'; json.dump(pj, open(tmp, 'w'), indent=1); os.replace(tmp, props)


def main(a):
    def opt(k, d):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    if '--check-compiled' in a: import mv_foliage_lod as MF; sys.exit(MF.check_compiled(*a[1:2]))
    addon = os.path.abspath(opt('--addon', os.environ.get('MV_OUT') or os.path.join(OUT, 'addon'))); out = os.path.abspath(opt('--out', addon)); base = os.path.dirname(addon)
    if '--drop' in a: drop(out); return 0
    src = opt('--src', os.path.join(base, 'foliage_src')); rp = opt('--report', os.path.join(os.path.dirname(out), 'foliage_lods.json')); sh = opt('--sheets', None); props = opt('--props', os.path.join(os.path.dirname(out), 'props.json')); dry = '--dry' in a; unit = opt('--unit', None); unit = float(unit) if unit else next((r['unit'] for r in (json.load(open(rp)).values() if os.path.exists(rp) else ()) if r.get('unit')), FV.K); names = [x for x in a if not x.startswith('--')] or list(STOCK) + list(OWN)
    bad = [n for n in names if n not in STOCK and n not in OWN]
    if bad: sys.exit('lod_foliage: unknown %s (known: %s)' % (' '.join(bad), ' '.join(list(STOCK) + list(OWN))))
    if not 3 <= unit <= 60: sys.exit('lod_foliage: --unit is world units per threshold unit (14.4 assumed, 7.2 the half-height rule), not %g' % unit)
    if '--rescale' in a: return rescale(out, rp, unit, [x for x in a if not x.startswith('--')])
    if os.environ.get('MV_FOLIAGE_LODS', '1') == '0': print('lod_foliage: MV_FOLIAGE_LODS=0, nothing written'); return 0
    rep = {}; print('lod_foliage: %g u per threshold unit' % unit)
    for n in names:
        # an own model is always built from its chain before this tool
        bk = os.path.join(addon, 'models/mv', OWN[n], n + '.vmdl.bak_fol') if n in OWN else None
        if bk and os.path.exists(bk):
            if '_fol1_lod3d' in open(bk[:-8], encoding='utf-8').read(): shutil.copyfile(bk, bk[:-8])
            else: os.remove(bk)                                  # lod_decimate / gmod_assets has made a new chain since
        M = work(n, dict(src=src, addon=addon, sheets=sh, unit=unit), log=lambda x: print(x, flush=True)); P = M['lods'][0][2]['position$0'][:, :3]; M['rep']['bounds'] = [P.min(0).round(2).tolist(), P.max(0).round(2).tolist()]; M['rep']['files'] = [] if dry else write(M, out); rep[n] = M['rep']
        print('%-34s %s  ->  %s  (%.0f s)' % (n, ' '.join('%d@%g' % (k, t) for t, k in M['rep']['old']), ' '.join('%d@%g' % (k, t) for t, k, _ in M['rep']['new']), M['rep']['seconds']), flush=True)
        old = json.load(open(rp)) if os.path.exists(rp) else {}; old[n] = M['rep']; json.dump(old, open(rp + '.tmp', 'w'), indent=1, default=float); os.replace(rp + '.tmp', rp)
    if not dry: register(props, {n: r for n, r in rep.items() if any(re.search(r'_fol\d_lod3d$', x[2]) for x in r['new'])})
    print('->', rp); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
