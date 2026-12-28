"""Builds both tanks of mg_coldfront from code: meshes with 4 LODs, textures, hulls, materials, model files and parts.json.

    python build.py                      both tanks, everything (run it under watchdog.py)
    python build.py w --mesh             geometry and parts.json only, 2 s: the loop while modelling (shots.py then draws in plain colours)
    python build.py e --quick            1024 textures, first skin only
    python build.py w --only turret      builds one part's budget table and stops: what costs the triangles
    CF_TANK_PARTS=file                   writes parts.json there instead of beside this file: for a trial build while others read it
    --out DIR (default D:/work/warfare3/models/tanks/out, or $CF_TANK_OUT), --skins camo,plain, --no-wreck

Output: <out>/<model>/ models/coldfront/<model>/*.smd *.vmdl and materials/models/coldfront/<model>/*.png *.vmat (addon content layout), and
<out>/<side>.pkl, the meshes that check.py and shots.py read. Rendered with our own renderer only, never compiled here. AI-generated (Claude) for skink52.
"""
import argparse, importlib, json, os, pickle, sys, time
import numpy as np
from PIL import Image
import tankkit as K
import tankmat as M
import tankpaint as TP
import modelio
import decalkit as DK

OUT = os.environ.get('CF_TANK_OUT', 'D:/work/warfare3/models/tanks/out'); PREFIX = 'coldfront'
# skins of hull, turret, barrel, roof_mg: tankpaint.skins(side) = 0 camo, 1 winter, 2 camo damaged, 3 winter damaged, then a pair for each further paint. Tracks: 0..7 phases, 8 blur, 9..17 the
# same with the winter gear, then nine more for a paint with wheels of its own
BUDGET = {'hull': (10500, 3000, 1150, 400), 'turret': (8000, 2700, 1050, 320), 'barrel': (2500, 900, 350, 120), 'roof_mg': (2500, 500, 150, 40),
          'track': (5250, 2450, 1150, 310), 'wreck': (14000, 6000, 2000)}
TOTAL_MAX = (34000, 12000, 5000, 1500)          # MODEL_SPEC: 28,000, up to 34,000 if it shows
LOD_T = [0.0, 30.0 / 16, 75.0 / 16, 170.0 / 16]           # modelio multiplies by 16; as mg_monsoon's guns but a little further out: a tank is 5 x their size
BLOCK = (576, 288, 160)                                   # tanks with LOD_BLOCKS: size of the squares in a 2048 atlas that hold the charts of LOD1, 2, 3
LOD_AT = (90, 700, 1700, 3600)                            # u: where shots.py shows each LOD (estimate from monsoon's measured switches at 1080p)


def load(side):
    """the tank's module; marks_<side>.py beside it, if there is one, brings its painted marks (MARKS, see decalkit.py)"""
    T = importlib.import_module('tank_' + side)
    if not hasattr(T, 'MARKS'): T.MARKS = importlib.import_module('marks_' + side).MARKS if os.path.exists(os.path.join(K.HERE, 'marks_%s.py' % side)) else []
    if hasattr(T, 'in_hull'): T.WRECK_POSE = dict(hull=T.in_hull, turret=T.in_turret, barrel=T.in_gun)
    elif hasattr(T, 'W_HULL'): tur = lambda p: T.W_TUR[1] @ np.asarray(p, float) + T.W_TUR[0]; T.WRECK_POSE = dict(hull=lambda p: T.W_HULL[1] @ np.asarray(p, float) + T.W_HULL[0], turret=tur, barrel=lambda p: tur(T.W_GUN @ np.asarray(p, float) + K.TRUNNION))
    return T


# ---------------------------------------------------------------- a tank with LOD_BLOCKS = True: every LOD has its own charts, baked from its own shapes among the parts that LOD has
def each_lod(f, drop, levels=(0, 1, 2, 3), min_sides=None):
    """f(k) once per level, each with a chart list of its own; f may branch on k.lod"""
    out = []
    for l in levels:
        k = K.TankKit(l, drop)
        if min_sides: k.min_sides = min_sides
        f(k); out.append(k.mesh())
    return out


def both_states(a, b):
    """one mesh for the bake: a, and those faces of b (the same part in another state, same chart list) whose charts a never draws"""
    assert len(a.charts) == len(b.charts), 'the two states of a part must list the same charts (use upto=-1 for what a state lacks): %d, %d' % (len(a.charts), len(b.charts))
    q = np.isin(b.FC, np.setdiff1d(b.FC, a.FC)); m = a.copy(); n = len(a.V); m.V, m.N, m.T = [np.vstack(x) for x in ((a.V, b.V), (a.N, b.N), (a.T, b.T))]
    m.F = np.vstack([a.F, b.F[q] + n]); m.FC = np.r_[a.FC, b.FC[q]]; m.FP = np.r_[a.FP, b.FP[q] + len(a.parts)]; m.parts = list(a.parts) + list(b.parts)
    m.ID = np.r_[a.ID, b.ID[q] + a.ID.max() + 1]; m.RW = np.r_[a.RW, b.RW[q]]; m.charts = a.charts; return m


def bake_own(T, side, P, piv, names, size, skins, occ, stencils, where, swap=None):
    """atlas of a tank with LOD_BLOCKS: LOD0's charts fill the sheet, LOD1..3 sit in squares along its top edge. names: parts of the atlas; occ(l) -> triangles that shade
    LOD l; returns {skin: maps}, {part: [uv per LOD]}, densities"""
    n = max(len(P[a]) for a in names); s = [size * b // 2048 for b in where]; at = np.cumsum([0] + s[::-1])[::-1]; at = [size - int(at[0]) + int(at[i + 1]) for i in range(len(s))]
    sky = [[0, 0, size - sum(s)]] + [[x, q, q] for x, q in zip(at[::-1], s[::-1])]; UV = {a: [] for a in names}; dens = []; out = None; part = []
    for l in range(n):
        if swap: break
        ms = [moved(both_states(P[a][l], P[a + '_dmg'][l]) if a + '_dmg' in P else P[a][l], piv[a]) for a in names]; m = M.join(ms); z = size if not l else s[l - 1]
        use = np.isin(np.arange(len(m.charts)), m.FC) if getattr(T, 'PRUNE', False) else np.ones(len(m.charts), bool)          # PRUNE: no texels for pieces this LOD leaves out
        d, q_ = (M.pack_tight if getattr(T, 'TIGHT', False) else M.pack)([c for c, u in zip(m.charts, use) if u], z, sky0=None if l else sky, gut=3 if l < 2 else 2); r = [(0, 0, 1, 1, False)] * len(use); i = 0; dens.append(d * 2048 / size)
        for j, q in zip(np.flatnonzero(use), q_): r[j] = q
        for a, q in zip(names, ms):
            uv = lambda e: M.atlas_uv(e, r[i:i + len(q.charts)], z) * z / size + ([at[l - 1] / size, 0] if l else [0, 0]); UV[a].append(uv(P[a][l]))
            if a + '_dmg' in P: UV.setdefault(a + '_dmg', []).append(uv(P[a + '_dmg'][l]))
            i += len(q.charts)
        part.append((m, ms, r, z))
    if swap: dens = swap[1]; part = [(M.join(ms), ms, r, z) for l, (r, z) in enumerate(swap[0]) for ms in ([moved(both_states(P[a][l], P[a + '_dmg'][l]) if a + '_dmg' in P else P[a][l], piv[a]) for a in names],)]          # same places in the sheet, other faces
    if skins is None: return None, UV, dens
    if getattr(T, 'DMG_AO', False) and any('dmg' in s for s in skins) and not swap:          # the damaged skins are a bake of their own: the damaged tank's faces among its own parts, with an occlusion map of their own
        sw = ([p[2:] for p in part], dens); Q = {**P, **{a + '_dmg': P[a] for a in names if a + '_dmg' in P}, **{a: P[a + '_dmg'] for a in P if a + '_dmg' in P}}; dm = tuple(s for s in skins if 'dmg' in s)
        a_ = bake_own(T, side, P, piv, names, size, tuple(s for s in skins if 'dmg' not in s), occ, stencils, where, sw); b_ = bake_own(T, side, Q, piv, names, size, dm, lambda l, q=Q: occ(l, q), stencils, where, sw); return {**a_[0], **b_[0]}, UV, dens
    for l, (m, ms, r, z) in enumerate(part):
        k = 1 if not l else 2; f0 = 0; al = []; own = np.zeros((2, len(m.F)), bool)          # own: faces only the damaged state draws, faces it has lost
        for a, q in zip(names, ms):
            for tag in getattr(T, 'ALONE', {}).get(a, ()): fm = np.zeros(len(m.F), bool); g = np.isin(q.ID, [i for i, t in P[a][l].idtag.items() if t == tag]); fm[f0:f0 + len(q.F)] = g; al.append((fm, tri3(q)[g], None))
            if getattr(T, 'DMG_OCC', False) and a + '_dmg' in P: fm = np.zeros(len(m.F), bool); fm[f0 + len(P[a][l].F):f0 + len(q.F)] = True; al.append((fm, occ(l, {**P, **{x[:-4]: v for x, v in P.items() if x.endswith('_dmg')}}), None)) if fm.any() else None
            if a + '_dmg' in P: b = P[a + '_dmg'][l]; n0 = len(P[a][l].F); key = lambda e: np.round(e.V[e.F].mean(1) * 50).astype(np.int64) @ [1, 100003, 10000600009]; own[0, f0 + n0:f0 + len(q.F)] = True; own[1, f0:f0 + n0] = ~np.isin(key(P[a][l]), key(b))
            f0 += len(q.F)
        t = M.bake_atlas(m, side, z * k, skins, occ(l), stencils=[q for q in stencils if q.get('first', 0) <= l <= q.get('last', 3)], hits=T.HITS, rects=(dens[l] * size / 2048 * k, [(x * k, y * k, w * k, h * k, tn) for x, y, w, h, tn in r]), alone=al, states=own if getattr(T, 'DMG_EDGE', False) else None, share=getattr(T, 'SHARE_AO', False))
        if not l: out = t; continue
        for sk in skins:
            q = M.shrink(t[sk], k); r_ = q['rough'].astype(np.float32) / 255; q['rough'] = np.clip(255 * (r_ + getattr(T, 'FAR_ROUGH', 0.0) * (0.35 if TP.of(side, sk).get('full') else 1) * np.clip((0.65 - r_) / 0.2, 0, 1)) + 0.5, 0, 255).astype(np.uint8)          # smoother shapes shine in one piece: their satin paint is made duller
            for c in ('color', 'rough', 'metal', 'normal', 'ao'): out[sk][c][:z, at[l - 1]:at[l - 1] + z] = q[c]
    a0 = out[skins[0]]['ao']
    for sk in skins: out[sk]['ao'] = a0
    for sk in skins:          # one array for what further paints share: less memory, one entry in the pickle
        r = TP.base_of(side, sk, skins)
        if r: out[sk] = dict(out[r], color=out[sk]['color'])
    return out, UV, dens


def match_lods(T, P, UV, tx, piv, belt, size, wreck=None):
    """tone of the coarse levels (tank_x.MATCH = True): a level without the small parts lacks their shadows and comes out lighter. Draws LOD n - 1 and n from 16 sides at
    the switch distance and scales the colour of LOD n's texels, chart group by chart group, until both have the same brightness. Changes tx.
    wreck: the burnt belt's maps: the same for the wreck's levels (tank_x.MATCH_WRECK = True)"""
    import shots, tankgl as G
    from PIL import ImageDraw
    t = object.__new__(shots.Tank); t.__dict__.update(maps=tx, P=P, UV=UV, belt=belt, piv=piv, bx={}, wbelt=wreck); own = {'hull': 'a', 'gear': 'a', 'turret': 'b', 'barrel': 'b', 'roof_mg': 'b'} if not wreck else {'wreck': 'w'}; ats = sorted(set(own.values())); sk0 = next(iter(tx[ats[0]])); show = t.items if not wreck else lambda l, skin=None: t.wreck(l)
    for l in (1, 2, 3) if not wreck else (1, 2):
        keys = {}; fk = {}
        for n in [x for x in P if x.replace('_dmg', '') in own]:
            m = P[n][l]; c = m.V[m.F].mean(1); w = np.bincount(m.FC, minlength=len(m.charts)); cx = np.bincount(m.FC, c[:, 0], len(m.charts)) / np.maximum(w, 1); b = n.replace('_dmg', '')
            cy = np.bincount(m.FC, c[:, 1], len(m.charts)) / np.maximum(w, 1) if wreck else cx * 0          # the wreck's sides are not alike: each is toned by itself
            fk[n] = np.array([keys.setdefault((b, m.idtag.get(i, ''), int(np.floor(cx[k] / 50)), int(np.floor(cy[k] / 40 + 0.5))), len(keys)) for i, k in zip(m.ID, m.FC)], int)
        N = len(keys); assert N < 6 ** 3 - 1, N; code = lambda g: tuple(0.2 * ((g + 1) // 6 ** e % 6) for e in range(3)); bt = np.array([k[:2] for k in keys]); _, tag = np.unique(bt, axis=0, return_inverse=True); tag = tag.ravel(); V = []
        for a in range(0, 360, 45):
            for el in (0.12, 0.7):
                q = np.radians(a + 20); d = LOD_AT[l]; e = (np.cos(q) * d, np.sin(q) * d, 64 + d * el); fov = 2 * np.degrees(np.arctan(np.tan(np.radians(37.5)) * 384 / 1920 * (700 / d) * 1.05)); V.append((e, fov))
        draw = lambda i, v, **k: G.render(i, v[0], (10, 0, 52), 384, 216, v[1], **k)
        ids = []
        for it in show(l):
            n = {'track_l': 'gear', 'track_r': 'gear'}.get(it['name'], it['name'])
            if n not in fk: ids.append(dict(it, tex=None, tint=(0, 0, 0))); continue
            ids += [dict(it, tex=None, F=it['F'][fk[n] == g], tint=code(g)) for g in np.unique(fk[n])]
        num = []
        fl = [dict(it, tex=None, tint=(1, 0, 1)) for it in show(l - 1)]          # only where both levels show the tank: sky behind a lost corner is no matter of paint
        for v in V: q = draw(ids, v, mode='flat', flat=True, ss=1).astype(int); u = np.round(q / 51.0).astype(int); g = u @ [1, 6, 36] - 1; g[(np.abs(q - u * 51) > 1).any(2) | (g >= N) | (draw(fl, v, mode='flat', flat=True)[..., 1] > 2)] = -1; num.append(g)
        A = [draw(show(l - 1, skin=sk0), v).mean(2) for v in V]; fac = np.ones(N); org = {(a, s): m['color'].copy() for a in ats for s, m in tx[a].items()}
        def paint(skins):
            for a in ats:
                im = Image.new('F', (size, size), 1.0); dr = ImageDraw.Draw(im); todo = [(UV[n][l][P[n][l].F] if UV[n][l].ndim == 2 else UV[n][l].reshape(-1, 3, 2), fk[n]) for n in fk if own[n.replace('_dmg', '')] == a]
                for w in (5, 0):          # the gutters first, then the faces
                    for u, g in todo:
                        for p, x in zip(u * size, fac[g]): p = [tuple(z) for z in p]; dr.line(p + p[:1], fill=float(x), width=w) if w else dr.polygon(p, fill=float(x), outline=float(x))
                for s in skins: tx[a][s]['color'] = np.clip(org[(a, s)] * np.asarray(im)[..., None], 0, 255).astype(np.uint8)
            t.bx.clear(); G.free()
        for k in range(4):
            B = [draw(show(l, skin=sk0), v).mean(2) for v in V]; g = np.concatenate([x.ravel() for x in num]); q = g >= 0; g = g[q]; a_, b_ = [np.bincount(g, np.concatenate([x.ravel() for x in y])[q], N) for y in (A, B)]; c_ = np.bincount(g, minlength=N)
            ra = np.bincount(tag, a_)[tag] / np.maximum(np.bincount(tag, b_)[tag], 1e-6); ra[np.bincount(tag, c_)[tag] == 0] = 1; h = 25.0 * b_.sum() / max(c_.sum(), 1); fac = np.clip(fac * ((a_ + h * ra) / (b_ + h)) ** 1.1, 0.55, 1.35)          # few pixels: as its tag
            paint([sk0])
        paint(list(tx[ats[0]])); print(('wreck ' if wreck else '') + 'LOD%d toned to LOD%d: %d groups, %.2f .. %.2f, mean %.2f' % (l, l - 1, N, fac.min(), fac.max(), (fac * c_).sum() / c_.sum()), flush=True)
    G.free()


def pivots(T):
    r, t = np.array(K.RING), np.array(K.TRUNNION)
    return dict(hull=np.zeros(3), track_l=np.zeros(3), track_r=np.zeros(3), wreck=np.zeros(3), turret=r, barrel=r + t, roof_mg=np.array(T.MG))


def moved(m, t): q = m.copy(); q.ID, q.RW = m.ID, m.RW; q.V = q.V + t; return q


def tri3(m, t=(0, 0, 0)): return (m.V + np.asarray(t))[m.F]


# ---------------------------------------------------------------- geometry
def trim(T, P, piv):
    """tank_x.TRIM = parts whose LOD0 and LOD1 lose the triangles nobody can ever see (between two plates, under a lid, behind the tyres): they cost and show nothing. Asks the
    occlusion shader for the sky over seven points of every triangle, with the turret, the guns and both states of the body in several poses. Tags in TRIM_KEEP stay whole
    (check.py fills them to solids). Changes P"""
    import shots, tankgl as G
    t = object.__new__(shots.Tank); t.__dict__.update(maps={}, P=P, UV={n: [None] * 4 for n in P}, piv=piv, bx={('belt', 0): {'c': None}}, marks=None); B = np.array([(1, 1, 1), (8, 1, 1), (1, 8, 1), (1, 1, 8), (1, 6, 6), (6, 1, 6), (6, 6, 1)], float); B /= B.sum(1, keepdims=True); told = []
    for l in (0, 1):
        best = {}
        for d in (False, True) if getattr(T, 'DAMAGED', None) else (False,):
            for y, e, g in ((0, 0, (0, 0)), (0, 18, (60, 45)), (60, -8, (-90, 0)), (135, 6, (110, -10)), (200, -8, (0, 60)), (290, 10, (-45, 20))):
                it = [q for q in t.items(l, yaw=y, elev=e, mg=g, clay=True, dmg=d) if not q['name'].endswith('_belt')]; W = [(q['V'] @ q['R'].T + q['t'])[q['F']] for q in it]; n = [np.cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0]) for w in W]; i = 0
                n = np.vstack([np.repeat(x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9), len(B), 0) for x in n]); a = G.ao(np.vstack([np.einsum('kj,fjc->fkc', B, w).reshape(-1, 3) for w in W]), n, np.vstack(W), ground=0.0, dirs=240, size=2400, bounce=0.0, bias=0.12).reshape(-1, len(B)).max(1)
                for q, w in zip(it, W):
                    k = {'track_l': 'gear', 'track_r': 'gear'}.get(q['name'], q['name']); k = k + '_dmg' if d and k + '_dmg' in P else k; best[k] = np.maximum(best.get(k, 0), a[i:i + len(w)]); i += len(w)
        for k in [k for k in P if k.replace('_dmg', '') in T.TRIM]:
            m = P[k][l]; tag = np.array([m.idtag.get(i, '') for i in m.ID]); on = (best[k] > 1e-4) | np.isin(tag, getattr(T, 'TRIM_KEEP', ())); told.append('%s LOD%d %d' % (k, l, (~on).sum()))
            for x in ('F', 'FC', 'FP', 'ID', 'RW'): setattr(m, x, getattr(m, x)[on])
            m.tris = {g: int((tag[on] == g).sum()) for g in m.tris}
    G.free(); print('triangles nobody can see, left out: ' + ', '.join(told), flush=True)


def trim_wreck(T, P, dirs=400, size=2400, least=100, bare=2000):
    """tank_x.TRIM_WRECK = True: every level of the burnt-out wreck loses the triangles nobody can ever see. It never moves, so one pose will do: a triangle goes when
    the views from outside (`dirs` of them all round, down to the ground, 6 pixels a unit) together show less than `least` pixels of it. What only the track hides stays when it would show `bare` pixels without the track (the
    sprocket's drum, say: check.py open looks at the wreck without its tracks). tank_x.TRIM_LOW = 15: what reaches higher than that counts from below as well: a player looks up under
    lids and bins; without those faces the sky shows through the slot. tank_x.TRIM_WHOLE = tags that lose nothing. tank_x.TRIM_LEAST = another `least`. Changes P"""
    import tankgl as G
    told = []; low = getattr(T, 'TRIM_LOW', None); least = getattr(T, 'TRIM_LEAST', least)
    for l, m in enumerate(P['wreck']):
        b = P['wreck_belt'][l]; it = [dict(V=x.V, F=x.F[:, ::-1], R=np.eye(3), t=np.zeros(3)) for x in (m, b)]; seen, open_ = [G.backfaces(q, dirs, size, 0.0)[0][0] for q in (it, it[:1])]          # turned round, so that the faces counted are those one sees
        if low is not None: up = m.V[m.F][..., 2].max(1) > low; seen = seen + np.where(up, G.backfaces(it, dirs, size, None)[0][0] - seen, 0)
        tag = np.array([m.idtag.get(i, '') for i in m.ID]); on = (seen >= least) | (open_ >= bare) | np.isin(tag, getattr(T, 'TRIM_WHOLE', ())); told.append('LOD%d %d' % (l, (~on).sum()))
        for x in ('F', 'FC', 'FP', 'ID', 'RW'): setattr(m, x, getattr(m, x)[on])
        m.tris = {g: int((tag[on] == g).sum()) for g in m.tris}
    G.free(); print('wreck: triangles nobody can see, left out: ' + ', '.join(told), flush=True)


def meshes(T, wreck=True):
    """{part: [mesh per LOD]}: hull turret barrel roof_mg gear (left running gear) belt (left belt) wreck"""
    if getattr(T, 'LOD_BLOCKS', False):
        D = getattr(T, 'DROPS', {}); kw = getattr(T, 'BELT_KW', {}); P = {n: each_lod(f, D.get(n)) for n, f in T.PARTS.items()}; P['gear'] = each_lod(T.gear, D.get('gear'))
        P['belt'] = [K.belt_mesh(T.BELT, T.TW, T.TY, l, **kw) for l in range(4)]
        for n, f in T.DAMAGED.items(): P[n + '_dmg'] = each_lod(f, D.get(n))
        if wreck: P['wreck'] = each_lod(T.wreck, D.get('wreck'), (1, 2, 3), 7); P['wreck_belt'] = [T.wreck_belt(l) for l in (1, 2, 3)]          # both tracks in one mesh
        return P
    P = {n: K.lods(f, drop=getattr(T, 'DROPS', {}).get(n)) for n, f in T.PARTS.items()}; P['gear'] = K.lods(T.gear); P['belt'] = [K.belt_mesh(T.BELT, T.TW, T.TY, l) for l in range(4)]
    if wreck:
        ms = []
        for l in (1, 2, 3):
            k = K.TankKit(l); k.min_sides = 7; T.wreck(k); ms.append(k.mesh()); ms[-1].charts = [dict(c) for c in ms[0].charts] if l > 1 else ms[-1].charts
        P['wreck'] = ms; bm = K.belt_mesh(T.BELT, T.TW, T.TY, 1); P['wreck_belt'] = [bm, K.belt_mesh(T.BELT, T.TW, T.TY, 2), K.belt_mesh(T.BELT, T.TW, T.TY, 3)]
    return P


def counts(P, T=None):
    """triangles per part and LOD as the game draws them (each track = gear + belt), and the total of a living tank"""
    c = {n: [len(m.F) for m in P[n]] for n in ('hull', 'turret', 'barrel', 'roof_mg')}
    c['track_l'] = c['track_r'] = [len(a.F) + len(b.F) for a, b in zip(P['gear'], P['belt'])]; tot = [sum(c[n][l] for n in c) for l in range(4)]
    for n in ('hull', 'turret'):
        if n + '_dmg' in P: c[n + '_dmg'] = [len(m.F) for m in P[n + '_dmg']]
    if 'wreck' in P: c['wreck'] = [len(a.F) + (1 if getattr(b, 'pair', False) else 2) * len(b.F) for a, b in zip(P['wreck'], P['wreck_belt'])]
    return c, tot


def budget(T, n): return {**BUDGET, **getattr(T, 'BUDGET', {})}['track' if n.startswith('track') else n.replace('_dmg', '')]


def table(P, c, tot, tags=None, T=None):
    print('%-9s %s' % ('part', ' '.join('%14s' % ('LOD%d' % l) for l in range(4))))
    for n, v in c.items(): b = budget(T, n); print('%-9s %s' % (n, ' '.join('%6d /%6d%s' % (x, y, '!' if x > y else ' ') for x, y in zip(v, b))))
    print('%-9s %s' % ('all', ' '.join('%6d /%6d%s' % (x, y, '!' if x > y else ' ') for x, y in zip(tot, TOTAL_MAX))))
    for n in ([x for x in ('hull', 'turret', 'barrel', 'roof_mg', 'gear', 'wreck') if x in P and (x != 'wreck' or hasattr(T, 'LOD_BLOCKS'))] if tags is None else tags):
        t = [m.tris for m in P[n]]; print('  %s: %s' % (n, ', '.join('%s %s' % (k, '/'.join(str(x.get(k, 0)) for x in t)) for k in t[0])))


# ---------------------------------------------------------------- files
def smd(path, sets):
    """sets: [(vertices, normals, faces, uv (nv, 2), material name)]; uv v counts from the top of the image, SMD wants it from the bottom; ModelDoc turns 90 degrees"""
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for V, N, F, uv, mat in sets:
        a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2; F = F[a >= 1e-6]
        T = np.column_stack([V[:, 1], -V[:, 0], V[:, 2], N[:, 1], -N[:, 0], N[:, 2], uv[:, 0], 1 - uv[:, 1]])
        s = ['0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f' % tuple(t) for t in T]
        for f in F: L.append(mat); L += [s[i] for i in f]
    L.append('end'); open(path, 'w', newline='\n').write('\n'.join(L) + '\n')


def groups(txt, default, others):
    """adds MaterialGroups (skins 1..) to a modelio vmdl: others = [(name, {default vmat: vmat})]; the order is the index of the Skin input"""
    g = ''
    for name, mp in others:
        g += '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n%s\t\t\t\t\t\t]\n\t\t\t\t\t},\n' % (name,
            ''.join('\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n' % (a, b) for a, b in mp.items()))
    k = 'global_default_material = ""\n\t\t\t\t\t},\n'; assert txt.count(k) == 1; return txt.replace(k, k + g)


def save(p, a): Image.fromarray(a).save(p, compress_level=3)


def write_set(out, rel, name, m, shared=None, alpha=False):
    """one map set as PNG + vmat; shared: names of maps another set already wrote (normal, ao)"""
    d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); t = dict(shared or {})
    for k in ('color', 'normal', 'rough', 'metal', 'ao'):
        if k in t: continue
        save(os.path.join(d, '%s_%s.png' % (name, k)), m[k]); t[k] = '%s/%s_%s.png' % (rel, name, k)
    if alpha: save(os.path.join(d, name + '_trans.png'), m['alpha'])
    vm = '%s/%s.vmat' % (rel, name)
    modelio.write_vmat(out, vm, t, comment='%s (mg_coldfront tank, all computed, AI-generated)' % name, alpha='%s/%s_trans.png' % (rel, name) if alpha else None, **detail(d, rel, name, m))
    return vm, t


def detail(d, rel, name, m):
    """tiling grain over the paint for sets that bring one (tank_x.DETAIL): one texture a tank, a mask a set, the vmat's lines. Option names from Valve's
    csgo_complex materials; not seen in CS2 yet"""
    if m.get('detail') is None: return {}
    p = '%s/%s.png' % (rel, m['dname']); save(os.path.join(d, m['dname'] + '.png'), m['detail']); save(os.path.join(d, name + '_dmask.png'), m['dmask'])
    return dict(extra=('F_DETAIL_TEXTURE 1', 'TextureDetail "%s"' % p, 'TextureDetailMask "%s/%s_dmask.png"' % (rel, name), 'g_vDetailTexCoordScale "[%.3f %.3f]"' % (m['dscale'], m['dscale']), 'g_flDetailBlendFactor "1.000"'))


def build(side, args):
    t0 = time.time(); T = load(side); P = meshes(T, not args.no_wreck); piv = pivots(T); trim(T, P, piv) if getattr(T, 'TRIM', ()) else None; trim_wreck(T, P) if getattr(T, 'TRIM_WRECK', False) and 'wreck' in P else None; TP.split_charts(P) if getattr(T, 'LOD_BLOCKS', False) else None; TP.guard(side, T.MARKS, piv, DK.picture); [q.update(solid=1) for m in P['gear'] for q in m.parts]; c, tot = counts(P)          # wheels turn and share texels: one colour
    print('\n%s: meshes in %.1f s, belt %.1f u, %d links, pitch %.3f u' % (T.NAME, time.time() - t0, T.BELT.L, T.BELT.n, T.BELT.pitch)); table(P, c, tot, T=T)
    if getattr(T, 'LOD_BLOCKS', False): return build_own(T, side, args, P, c, tot, piv, t0)
    out = os.path.join(args.out, T.NAME); mr, rr = 'models/%s/%s' % (PREFIX, T.NAME), 'materials/models/%s/%s' % (PREFIX, T.NAME); os.makedirs(os.path.join(out, mr), exist_ok=True)
    A = M.join([P['hull'][0], P['gear'][0]]); Bm = M.join([moved(P[n][0], piv[n]) for n in ('turret', 'barrel', 'roof_mg')]); size = 1024 if args.quick else 2048
    skins = tuple(args.skins.split(',')) if args.skins else TP.skins(side)[:1] if args.quick else TP.skins(side)
    tx = {}; dens = {}; rects = {}; atl = {'a': A, 'b': Bm}
    for a, m in atl.items(): rects[a] = M.pack(m.charts, size); dens[a] = rects[a][0] * (2048 / size)
    nh = len(P['hull'][0].charts); nt, nb = len(P['turret'][0].charts), len(P['barrel'][0].charts)
    sl = dict(hull=('a', 0, nh), gear=('a', nh, None), turret=('b', 0, nt), barrel=('b', nt, nt + nb), roof_mg=('b', nt + nb, None))
    UV = {n: [M.atlas_uv(m, rects[a][1][i:j], size) for m in P[n]] for n, (a, i, j) in sl.items()}
    if 'wreck' in P: rects['w'] = M.pack(P['wreck'][0].charts, size); dens['w'] = rects['w'][0] * (2048 / size); UV['wreck'] = [M.atlas_uv(m, rects['w'][1], size) for m in P['wreck']]
    print('texels per unit at 2048: ' + ', '.join('%s %.2f' % x for x in dens.items()))
    belt = M.phases(M.belt_maps(T.SIDE, T.TW, T.BELT.pitch))
    if not args.mesh:
        both = [tri3(P['gear'][0]), tri3(K.mirrored(P['gear'][0])), tri3(P['belt'][3]), tri3(K.mirrored(P['belt'][3]))]
        st = {a: [M.number(q.pop('text'), **q) for q in [dict(x) for x in T.STENCILS.get(a, [])]] for a in 'ab'}
        occ = {'a': np.vstack([tri3(P['hull'][0]), tri3(P['turret'][1], piv['turret'])] + both), 'b': np.vstack([tri3(P[n][0], piv[n]) for n in ('turret', 'barrel')] + [tri3(P['hull'][1])])}
        for a, m in atl.items(): tx[a] = M.bake_atlas(m, side, size, skins, occ[a], stencils=st[a], hits=T.HITS, rects=rects[a])
        if 'wreck' in P:
            w = P['wreck'][0]
            tx['w'] = M.bake_atlas(w, side, size, ('burnt',), np.vstack([tri3(w), tri3(P['belt'][3]), tri3(K.mirrored(P['belt'][3]))]), hits=T.HITS, rects=rects['w'])
        vm = {}
        for a in tx:
            first = None
            for sk, m in tx[a].items():
                sh = {k: first[k] for k in (('normal', 'ao') if 'dmg' not in sk else ('ao',))} if first else None
                vm[(a, sk)], t = write_set(out, rr, '%s_%s_%s' % (T.NAME, a, sk), m, sh); first = first or t
        for i, m in enumerate(belt): vm[('belt', i)], _ = write_set(out, rr, '%s_belt_%s' % (T.NAME, 'blur' if i == 8 else 'phase%d' % i), m, alpha=True)
        write_models(T, P, UV, vm, out, mr, skins)
    info = parts_json(T, P, c, tot, piv, dens, skins); print('%s done in %.0f s -> %s' % (T.NAME, time.time() - t0, out))
    pickle.dump(dict(side=side, name=T.NAME, P=P, UV=UV, tex=tx, belt=[{k: v for k, v in b.items()} for b in belt], piv=piv, info=info, size=size),
        open(os.path.join(args.out, side + '.pkl'), 'wb'), protocol=4)
    return info


def build_own(T, side, args, P, c, tot, piv, t0):
    """build() of a tank with LOD_BLOCKS: two atlases with a square for each LOD, damaged hull and turret as a body group, a burnt belt for the wreck"""
    out = os.path.join(args.out, T.NAME); mr, rr = 'models/%s/%s' % (PREFIX, T.NAME), 'materials/models/%s/%s' % (PREFIX, T.NAME); size = 1024 if args.quick else 2048; os.makedirs(os.path.join(out, mr), exist_ok=True)
    skins = tuple(args.skins.split(',')) if args.skins else TP.skins(side)[:1] if args.quick else TP.skins(side); tx = {}; UV = {}; dens = {}; go = not args.mesh; fl = K.mirrored
    st = {a: [M.number(q.pop('text'), **q) for q in [dict(x) for x in T.STENCILS.get(a, [])]] for a in 'ab'}; g = lambda l: [tri3(P['gear'][l]), tri3(fl(P['gear'][l])), tri3(P['belt'][3]), tri3(fl(P['belt'][3]))]
    occ = {'a': lambda l, Q=P: np.vstack([tri3(Q['hull'][l]), tri3(Q['turret'][max(l, 1)], piv['turret'])] + g(l)),
           'b': lambda l, Q=P: np.vstack([tri3(Q[n][l], piv[n]) for n in ('turret', 'barrel')] + [tri3(Q['hull'][max(l, 1)])])}
    if 'wreck' in P: occ['w'] = lambda l: np.vstack([tri3(P['wreck'][l]), tri3(P['wreck_belt'][2])])
    for q in st['a'] + st['b']: q['first'] = DK.first_lod(q, T.MARKS, piv)          # no number twice: the overlay carries it at LOD0 and 1
    for q in DK.stencils(T.MARKS, piv): st['a' if q['part'] == 'hull' else 'b'].append(q)          # big marks go into the atlas from LOD2 on, where the overlay has ended
    if 'wreck' in P: st['w'] = DK.on_wreck(T, T.MARKS)
    for a, names in (('a', ('hull', 'gear')), ('b', ('turret', 'barrel', 'roof_mg')), ('w', ('wreck',))):
        if a == 'w' and 'wreck' not in P: continue
        t, u, d = bake_own(T, side, P, {**piv, 'gear': np.zeros(3)}, names, size, (('burnt',) if a == 'w' else skins) if go else None, occ[a], st.get(a, ()), getattr(T, 'BLOCK', BLOCK) if a != 'w' else getattr(T, 'BLOCK_W', (448, 224)))
        UV.update(u); dens[a] = d[0]; print('atlas %s: texels per unit at 2048, LOD by LOD: %s' % (a, ' '.join('%.2f' % x for x in d)), flush=True)
        if go: tx[a] = t; [m.update(T.DETAIL(m)) for m in t.values() if hasattr(T, 'DETAIL')]; [m.update(dmask=(m['dmask'] * (1 - 0.95 * m['metal'].astype(np.float32) / 255)).astype(np.uint8)) for sk, m in t.items() if TP.of(side, sk).get('full') and 'dmask' in m]          # no grain of paint on polished metal
        if go and a == 'a' and getattr(T, 'FLAT', ()): [M.flatten([q for sk, q in t.items() if not TP.base_of(side, sk, t)], P['gear'][l], UV['gear'][l], T.FLAT, size, getattr(T, 'FLAT_GAIN', 1.0)) for l in (0, 1)]          # tank_x.FLAT = materials of the wheels whose relief moves into the normal map
    bm = M.belt_maps(T.SIDE, T.TW, T.BELT.pitch); belt = M.phases(bm); wb = T.burnt_belt(bm); vm = {}
    if go and getattr(T, 'MATCH', False): match_lods(T, P, UV, tx, piv, belt, size)
    if go and getattr(T, 'MATCH_WRECK', False) and 'wreck' in P: match_lods(T, P, UV, tx, piv, belt, size, wb)
    mk = DK.build(T.MARKS, P, UV, tx if go else None, piv, [s for s in skins if not TP.marks_of(side, s, skins)]) if T.MARKS else None; print('marks: %s' % mk['info']) if mk else None
    spin = spin_sets(T, P, UV, tx['a'], size) if go and getattr(T, 'SPIN', ()) else {}
    if go:
        for a in tx:
            first = dm_ = None; mine = {}
            for sk, m in tx[a].items():
                sh = {k: first[k] for k in (('normal', 'ao') if 'dmg' not in sk else ('ao',))} if first else None
                if TP.of(side, sk).get('full') and sh: sh.pop('normal', None)
                if 'dmg' in sk and getattr(T, 'DMG_AO', False): sh = dict(ao=dm_['ao']) if dm_ else None
                if TP.base_of(side, sk, tx[a]): sh = {k: v for k, v in mine[TP.base_of(side, sk, tx[a])].items() if k != 'color'}          # only the colour is new
                vm[(a, sk)], t = write_set(out, rr, '%s_%s_%s' % (T.NAME, a, sk), m, sh); first = first or t; dm_ = dm_ or (t if 'dmg' in sk else None); mine[sk] = t
        first = None
        for sk, m in (mk['tex'] if mk else {}).items(): vm[('marks', sk)], t = DK.write_vmat(out, rr, '%s_marks_%s' % (T.NAME, sk), m, first); first = first or t
        for sk, m in spin.items(): r = TP.base_of(side, sk, spin); vm[('spin', sk)], mine[sk] = write_set(out, rr, '%s_a_%s_spin' % (T.NAME, sk), m, {k: v for k, v in mine[r].items() if k != 'color'} if r else None)
        for i, m in enumerate(belt + [wb]): vm[('belt', i)], _ = write_set(out, rr, '%s_belt_%s' % (T.NAME, 'blur' if i == 8 else 'burnt' if i == 9 else 'phase%d' % i), m, alpha=True)
        write_models(T, P, UV, vm, out, mr, skins, mk)
    info = parts_json(T, P, c, tot, piv, dens, skins); print('%s done in %.0f s -> %s' % (T.NAME, time.time() - t0, out))
    pickle.dump(dict(side=side, name=T.NAME, P=P, UV=UV, tex=tx, belt=belt, wbelt=wb, spin=spin, marks=mk, piv=piv, info=info, size=size), open(os.path.join(args.out, side + '.pkl'), 'wb'), protocol=4); return info


def spin_sets(T, P, UV, tx, size):
    """tank_x.SPIN = tags of the running gear that turn: atlas a at half size with those wheels blurred round their hubs, for the tracks' blur skins (8 and 17). {skin: maps}"""
    out = {}; hub = [(x, T.WZ) for x in T.WX] + [(x, z) for x, z in getattr(T, 'ROLL', [])] + [T.IDLER[:2], T.SPROCKET[:2]]
    for sk in [s for s in tx if 'dmg' not in s and (not TP.base_of(T.SIDE, s, tx) or TP.of(T.SIDE, s).get('wheels'))]:          # a paint that leaves the wheels alone needs none
        m = {k: (v.copy() if hasattr(v, 'copy') else v) for k, v in tx[sk].items()}
        for g, uv in zip(P['gear'], UV['gear']): M.spun(m, g, uv, np.isin(g.ID, [i for i, t in g.idtag.items() if t in T.SPIN]), hub, size, getattr(T, 'SPIN_SOFT', 0.0))
        det = {k: m.pop(k) for k in ('detail', 'dmask', 'dscale', 'dname') if k in m}; m = M.shrink(m, 2)
        if det: m.update(det, dmask=M.shrink(dict(dmask=det['dmask'], density=1), 2)['dmask'])
        out[sk] = m
    return out


def body_group(txt, nm, clean, dmg, rel):
    """second body group choice in a modelio vmdl: meshes `dmg` beside `clean` in every LOD; group "damage", choices "clean" and "damaged" """
    import re
    for a, b in zip(clean, dmg):
        q = re.search(r'\t{5}\{\n\t{6}_class = "RenderMeshFile"\n\t{6}name = "%s".*?\n\t{5}\},\n' % a, txt, re.S).group(0); txt = txt.replace(q, q + q.replace(a, b))
        q = re.search(r'\t{7}\{\n\t{8}mesh_name = "%s".*?\n\t{7}\},\n' % a, txt, re.S).group(0); txt = txt.replace(q, q + q.replace(a, b))
    ch = ''.join('\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\t_class = "BodyGroupChoice"\n\t\t\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\t\t\tmeshes = [ %s ]\n\t\t\t\t\t\t\t},\n' % (n, ', '.join('"%s"' % x for x in v)) for n, v in (('clean', clean), ('damaged', dmg)))
    g = '\t\t\t{\n\t\t\t\t_class = "BodyGroupList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "BodyGroup"\n\t\t\t\t\t\tname = "damage"\n\t\t\t\t\t\tchildren =\n\t\t\t\t\t\t[\n%s\t\t\t\t\t\t]\n\t\t\t\t\t\thidden_in_tools = false\n\t\t\t\t\t},\n\t\t\t\t]\n\t\t\t},\n' % ch
    k = '\t\t]\n\t\tmodel_archetype'; assert txt.count(k) == 1; return txt.replace(k, g + k)


def write_models(T, P, UV, vm, out, mr, skins, mk=None):
    n0 = T.NAME; bn = '%s_belt' % n0; S = lambda m, uv, mat: (m.V, m.N, m.F, uv, mat); Bv = lambda m: S(m, m.UV, bn)
    def model(part, sets, remaps, gr, hulls, surf='metal', th=LOD_T, dmg=()):
        nm = '%s_%s' % (n0, part); ms = []; hn = []
        for l, s in enumerate(sets): ms.append('%s_lod%d' % (nm, l)); smd(os.path.join(out, mr, ms[-1] + '.smd'), s)
        for i, h in enumerate(hulls): hn.append('%s_hull%d' % (nm, i)); modelio.write_hull_smd(os.path.join(out, mr, hn[-1] + '.smd'), [np.array(h, float)])
        txt = modelio.vmdl_text(nm, mr, ms, [(k + '.vmat', v) for k, v in remaps.items()], hn, surface=surf, lod_thresholds=th[:len(ms)], archetype='',
            entity='prop_dynamic')
        if dmg:
            dn = ['%s_dmg_lod%d' % (nm, l) for l in range(len(dmg))]; txt = body_group(txt, nm, ms, dn, mr)
            for d_, s in zip(dn, dmg): smd(os.path.join(out, mr, d_ + '.smd'), s)
        open(os.path.join(out, mr, nm + '.vmdl'), 'w', newline='\n').write(groups(txt, remaps, gr))
    k0 = skins[0]; mark = lambda s_: vm[('marks', s_)] if ('marks', s_) in vm else vm[('marks', TP.marks_of(T.SIDE, s_, skins))]          # further paints wear the first one's marks
    for part, a in (('hull', 'a'), ('turret', 'b'), ('barrel', 'b'), ('roof_mg', 'b')):
        mt = '%s_%s' % (n0, a); mn = '%s_marks' % n0; on = mk and part in mk['mesh']          # marks: a second material in the same mesh, LOD0 and 1, with the same skins
        ov = lambda p, l: [S(q, q.UV, mn) for q in (mk['mesh'].get(p, []) if on else [])[l:l + 1] if len(q.F)]; v = lambda s_: {vm[(a, k0)]: vm[(a, s_)], **({vm[('marks', k0)]: mark(s_)} if on else {})}
        model(part, [[S(m, uv, mt)] + ov(part, l) for l, (m, uv) in enumerate(zip(P[part], UV[part]))], {mt: vm[(a, k0)], **({mn: vm[('marks', k0)]} if on else {})}, [(s_, v(s_)) for s_ in skins[1:]], T.HULLS.get(part, []),
            dmg=[[S(m, uv, mt)] + ov(part + '_dmg', l) for l, (m, uv) in enumerate(zip(P[part + '_dmg'], UV[part + '_dmg']))] if part + '_dmg' in P else ())
    gm = '%s_a' % n0; mir = K.mirrored; ph = [('phase%d' % i if i < 8 else 'blur', {vm[('belt', 0)]: vm[('belt', i)]}) for i in range(1, 9)]
    if 'winter' in skins: ph += [(('phase%d_w' % i if i < 8 else 'blur_w'), {vm[('belt', 0)]: vm[('belt', i)], vm[('a', k0)]: vm[('a', 'winter')]}) for i in range(9)]
    for q in [q['id'] for q in TP.PAINTS[T.SIDE] if q.get('wheels') and q['id'] in skins]: ph += [('phase%d_%s' % (i, q) if i < 8 else 'blur_' + q, {vm[('belt', 0)]: vm[('belt', i)], vm[('a', k0)]: vm[('a', q)]}) for i in range(9)]
    for n_, mp in ph:          # a fast belt runs over blurred wheels
        w_ = 'winter' if n_.endswith('_w') else next((q for q in skins if n_.endswith('_' + q)), k0)
        if n_.startswith('blur') and ('spin', w_) in vm: mp[vm[('a', k0)]] = vm[('spin', w_)]
    for part, f in (('track_l', lambda m: m), ('track_r', mir)):
        model(part, [[S(f(g), uv, gm), Bv(f(b))] for g, uv, b in zip(P['gear'], UV['gear'], P['belt'])], {gm: vm[('a', k0)], bn: vm[('belt', 0)]}, ph,
            T.HULLS.get(part, []))
    if 'wreck' in P and hasattr(T, 'LOD_BLOCKS'):
        mt = '%s_w' % n0; model('wreck', [[S(m, uv, mt), Bv(b)] for m, uv, b in zip(P['wreck'], UV['wreck'], P['wreck_belt'])], {mt: vm[('w', 'burnt')], bn: vm[('belt', 9)]}, [], T.HULLS['wreck'])
    elif 'wreck' in P:
        mt = '%s_w' % n0
        model('wreck', [[S(m, uv, mt), Bv(b), Bv(mir(b))] for m, uv, b in zip(P['wreck'], UV['wreck'], P['wreck_belt'])], {mt: vm[('w', 'burnt')], bn: vm[('belt', 0)]}, [],
            T.HULLS['hull'] + T.HULLS['track_l'] + T.HULLS['track_r'] + [[tuple(np.array(p) + K.RING) for p in h] for h in T.HULLS['turret']])


def parts_json(T, P, c, tot, piv, dens, skins):
    par = dict(turret='hull', barrel='turret', roof_mg='turret'); r = lambda v: [round(float(x), 2) for x in v]; parts = {}
    tr = {n: [np.vstack([P['gear'][0].V, P['belt'][0].V])] for n in ('track_l',)}
    for n in ('hull', 'turret', 'barrel', 'roof_mg', 'track_l', 'track_r') + (('wreck',) if 'wreck' in P else ()):
        V = tr['track_l'][0] * [1, -1 if n == 'track_r' else 1, 1] if n.startswith('track') else np.vstack([P[n][0].V] + ([P['wreck_belt'][0].V] if n == 'wreck' else [])); p = par.get(n)
        parts[n] = dict(model='models/%s/%s/%s_%s.vmdl' % (PREFIX, T.NAME, T.NAME, n), parent=p, pivot_hull=r(piv[n]),
                        pivot_parent=r(piv[n] - (piv[p] if p else 0)), tris=c[n], bounds=[r(V.min(0)), r(V.max(0))],
                        materials=['a', 'belt'] if n.startswith('track') else ['w', 'belt'] if n == 'wreck' else ['a'] if n == 'hull' else ['b'],
                        skins=['phase%d' % i for i in range(8)] + ['blur'] + (['phase%d_w' % i for i in range(8)] + ['blur_w']) * ('winter' in skins) + [('phase%d_' % i if i < 8 else 'blur_') + q['id'] for q in TP.PAINTS[T.SIDE] if q.get('wheels') and q['id'] in skins for i in range(9)]
                        if n.startswith('track') else ['burnt'] if n == 'wreck' else list(skins), hulls=[[r(q) for q in h] for h in T.HULLS.get(n, [])])
        if n + '_dmg' in P: parts[n]['bodygroup'] = dict(name='damage', choices=['clean', 'damaged'], tris_damaged=c[n + '_dmg'])
    b = T.BELT
    w = [dict(kind='road', x=x, z=T.WZ, r=T.WR) for x in T.WX] + [dict(kind='roller', x=x, z=z, r=T.RR) for x, z in getattr(T, 'ROLL', [])] + [dict(kind='idler',
        x=T.IDLER[0], z=T.IDLER[1], r=T.IR), dict(kind='sprocket', x=T.SPROCKET[0], z=T.SPROCKET[1], r=T.PR, teeth=T.TEETH)]
    pts = {k: ([r(q) for q in v] if np.ndim(v) == 2 else r(v)) for k, v in T.POINTS.items()}; pts.update(muzzle=r(piv['barrel'] + [K.MUZZLE, 0, 0]), mg=r(T.MG))
    d = dict(name=T.NAME, units='Source units, +x forward, +y left, +z up; points and pivots in the hull frame unless _parent', box=list(K.BOX),
             ring=list(K.RING), trunnion=list(K.TRUNNION), muzzle=K.MUZZLE, elevation=[-8, 18], tris_total=tot, texels_per_unit={k: round(v, 2) for k, v in dens.items()},
             belt=dict(links=b.n, length=round(b.L, 2), pitch=round(b.pitch, 4), width=T.TW, y=T.TY, phase_step=round(b.pitch / 8, 4),
             forward='phase + 1 = belt pitch / 8 further on with the tank driving forward, both sides'), wheels=w, points=pts, paints=TP.listing(T.SIDE, skins), parts=parts, lod_at=list(LOD_AT), **({'limits': T.LIMITS} if hasattr(T, 'LIMITS') else {}))
    f = os.environ.get('CF_TANK_PARTS', os.path.join(K.HERE, 'parts.json')); o = json.load(open(f)) if os.path.exists(f) else {}; o[T.NAME] = d; txt = json.dumps(o, indent=1); import re
    txt = re.sub(r'\[\s+(-?[\d.]+(?:,\s+-?[\d.]+)*)\s+\]', lambda m: '[' + re.sub(r'\s+', ' ', m.group(1)) + ']', txt)
    open(f, 'w', newline='\n').write(txt + '\n'); return d


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('side', nargs='?', choices=('w', 'e'))
    ap.add_argument('--mesh', action='store_true'); ap.add_argument('--quick', action='store_true'); ap.add_argument('--only'); ap.add_argument('--out', default=OUT)
    ap.add_argument('--skins'); ap.add_argument('--no-wreck', action='store_true'); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.only:
        for sd in a.side or 'we':
            T = load(sd); f = T.gear if a.only == 'gear' else T.PARTS[a.only]; ms = K.lods(f); print(T.NAME, a.only, [len(m.F) for m in ms])
            [print('  %-10s %s' % (t, ' / '.join(str(m.tris.get(t, 0)) for m in ms))) for t in ms[0].tris]
        sys.exit()
    for sd in a.side or 'we': build(sd, a)
