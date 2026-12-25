"""Bakes and writes one prop: LOD meshes (same chart layout), atlas textures, vmat, vmdl, physics hulls, preview.
Spec 'hulls': a list of point sets (one convex hull each), or 'fit' / {'tol': u, 'max': n, 'ground': z} for hulls fitted to LOD0
(needs hull_fit.py on the path: mg_monsoon's tools/hull_fit.py, not in create/ yet; ground: the plane under which nothing is fitted, default the origin or the model's lowest point).
Settings (toolkit.json next to this file, see modelio.CONF; env vars otherwise): out_env (env var naming the output dir, default
CS2_ADDON_OUT), model_prefix ($CS2_MODEL_PREFIX, default props), preview_dir ($CS2_PREVIEW_DIR), stock_preview_dir
($STOCK_PREVIEW_DIR), tag (prefixed to the vmat comment), texel_density ({"px_per_unit", "min", "max"}: every opaque atlas is
sized from its charts' area for that density instead of the spec's 'size'; see atlas_size). Relative paths in toolkit.json are
relative to this folder.

From trenchwarfare-cs2/tools/build_prop.py (MIT), made project-neutral.
"""
import os, sys, time
import numpy as np
from PIL import Image
import bake, modelio, render, stock

CONF = modelio.CONF
HERE = os.path.dirname(__file__)
OUT = os.environ.get(CONF.get('out_env', 'CS2_ADDON_OUT'), os.path.join(HERE, '..', 'out', 'addon'))
PREV = os.path.join(HERE, CONF['preview_dir']) if 'preview_dir' in CONF else \
    os.environ.get('CS2_PREVIEW_DIR', os.path.join(os.path.dirname(os.path.abspath(OUT)), 'preview'))
ROOT = CONF.get('model_prefix') or os.environ.get('CS2_MODEL_PREFIX', 'props')
TAG = CONF.get('tag', '')


TEXEL = CONF.get('texel_density') or {}   # {"px_per_unit": 12.8, "min": 256, "max": 2048}; empty = sizes as the specs give them


def atlas_size(charts, g, spec):
    """atlas edge in px for one group: from the project's texel density target (toolkit.json "texel_density") when set, else the
    spec's size. Alpha-card groups (g['alpha']) keep their size: their texels are leaf/decal images, not surface detail.
    The target is reached up to the cap (spec 'atlas_max' or the project max); a prop that hits the cap is a candidate for tiling
    (stock) materials on its large surfaces."""
    size = g.get('size', spec.get('size', 1024))
    if not TEXEL or g.get('alpha') is not None or g.get('fixed'):
        return size
    d = float(TEXEL.get('px_per_unit', 12.8))
    area = sum(c['w'] * c['h'] for c in charts)
    need = np.sqrt(area * d * d / g.get('fill', 0.8)) * 1.06          # gutters and shelf waste
    lo, hi = int(TEXEL.get('min', 256)), int(spec.get('atlas_max', TEXEL.get('max', 2048)))
    # the smallest power of two that reaches 1/1.4 of the target's linear density: always rounding up cost up to 4x the texels
    # (a 5 m2 water jar got 2048^2 for 1293 px of need), this keeps every atlas within ~0.71..1.41x of the target
    slack = float(TEXEL.get('slack', 1.4))
    s = lo
    while s * slack < need and s < hi: s *= 2
    return s


def _hull_volume(P):
    from scipy.spatial import ConvexHull, QhullError
    try: return ConvexHull(np.asarray(P, float)).volume
    except QhullError: return 0.0


def build(name, spec, preview=True, cam=None):
    t0 = time.time()
    lods = spec['lods']
    m0 = lods[0]
    groups = {k: dict(v) for k, v in (spec.get('atlases') or {'main': dict(size=spec.get('size', 1024))}).items()}
    shaders = dict(spec['shaders'])
    if any(c['mat'] == 'decal' for c in m0.charts):
        groups['decal'] = dict(size=spec.get('decal_size', 512), alpha=lambda b: b['metal'], metal=False, fill=0.92)
        shaders['decal'] = decal_shader(spec['decal_imgs'])
    # split charts by atlas key; charts on stock materials skip the bake (a list value = variants picked per part)
    smap = spec.get('stock', stock.assign(name))
    chart_atlas = [('~' + _skey(smap[c['mat']], 0)) if c['mat'] in smap else c.get('atlas', 'main') for c in m0.charts]
    rel_dir = 'models/%s/%s' % (ROOT, name)
    mat_rel = 'materials/models/%s/%s' % (ROOT, name)
    os.makedirs(os.path.join(OUT, rel_dir), exist_ok=True)
    uvs = [np.zeros((len(m.V), 2)) for m in lods]
    vmats = {}
    previews = []
    for key, g in groups.items():
        ids = [i for i, a in enumerate(chart_atlas) if a == key]
        if not ids: continue
        g['size'] = atlas_size([m0.charts[i] for i in ids], g, spec)
        sub = submesh(m0, ids)
        baked = bake.bake(sub, shaders, size=g['size'], res=spec.get('res'), ground=spec.get('ground'),
                          fill=g.get('fill', 0.8), normal_strength=spec.get('normal_strength', 1.0))
        # recompute the atlas uv for every LOD with the same packing
        d, rects = bake.pack([m0.charts[i] for i in ids], g['size'], g.get('fill', 0.8))
        for li, m in enumerate(lods):
            idmap = {c: k for k, c in enumerate(ids)}
            vchart = np.full(len(m.V), -1); vchart[m.F.ravel()] = np.repeat(m.FC, 3)
            for c, k in idmap.items():
                sel = vchart == c
                if not sel.any(): continue
                R = rects[k]
                uvs[li][sel, 0] = (R[0] + m.T[sel, 0] * R[2]) / g['size']
                uvs[li][sel, 1] = (R[1] + m.T[sel, 1] * R[3]) / g['size']
        tname = name if key == 'main' else '%s_%s' % (name, key)
        tex = modelio.write_textures(OUT, mat_rel, tname, baked, metal=g.get('metal', spec.get('metal', False)))
        if g.get('alpha') is not None:
            a = g['alpha'](baked)
            Image.fromarray(modelio.to8(a)).save(os.path.join(OUT, mat_rel, tname + '_trans.png'))
            alpha = '%s/%s_trans.png' % (mat_rel, tname)
        else:
            alpha = None
        vm = '%s/%s.vmat' % (mat_rel, tname)
        modelio.write_vmat(OUT, vm, tex, comment=(TAG + ' ' if TAG else '') + '%s (procedural, AI-generated)' % tname, alpha=alpha,
                           backfaces=g.get('backfaces', False), **({'translucent': True} if g.get('translucent') else {}))
        vmats[key] = vm
        if g.get('alpha') is not None:
            baked = dict(baked, alpha=g['alpha'](baked), metal=np.zeros_like(baked['metal']))
        previews.append((sub, bake.atlas_uv(sub, rects, g['size']), baked))
    # SMDs: one material name per atlas, one per stock material (tiling uv per face corner)
    meshes = []
    skeys = sorted({k for c in m0.charts if c['mat'] in smap for k in (smap[c['mat']] if isinstance(smap[c['mat']], (list, tuple)) else [smap[c['mat']]])})
    stock.ensure(OUT, [stock.STOCK[sk]['vmat'] for sk in skeys])   # before the previews: generated tiling materials must exist
    for li, m in enumerate(lods):
        fuv = uvs[li][m.F]
        groups_ = []
        fmat = np.array([_skey(smap.get(m.charts[c]['mat'], ''), p) for c, p in zip(m.FC, m.FP)], object) if len(m.FC) else np.zeros(0, object)
        for key in vmats:
            ids = [i for i, a in enumerate(chart_atlas) if a == key]
            groups_.append(('%s_%s' % (name, key), np.isin(m.FC, ids) & (fmat == '')))
        for sk in skeys:
            fsel = fmat == sk
            if fsel.any(): fuv[fsel] = stock.uv_for(m, fsel, sk)
            groups_.append(('stock_%s' % sk, fsel))
            if li == 0: previews.append(stock_preview(m, fsel, fuv[fsel], sk))
        mn = '%s_lod%d' % (name, li)
        write_multi_smd(os.path.join(OUT, rel_dir, mn + '.smd'), m, fuv, groups_)
        meshes.append(mn)
    for sk in skeys:
        vmats['~' + sk] = stock.STOCK[sk]['vmat']
    stock.ensure(OUT, [stock.STOCK[sk]['vmat'] for sk in skeys])   # our stock copies (hessian ...) must exist or the vmdl fails to compile
    hull_names = []
    hs = spec.get('hulls', [])
    hfit = hs if isinstance(hs, dict) else ({} if hs == 'fit' else None)   # hulls='fit' / {'tol':, 'max':}: fitted to LOD0 (hull_fit.py)
    if hfit is None and len(hs) > 1:                                          # flat or tiny pieces of a ready-made fit (under 1 u3, as hull_fit.write_hulls): qhull stops at a flat one
        keep = [P for P in hs if _hull_volume(P) >= 1.0]
        if len(keep) < len(hs): print('  %s: %d collision crumb(s) under 1 u3 left out' % (name, len(hs) - len(keep))); hs = keep or hs
    for k, pts in enumerate(hs if hfit is None else []):
        hn = '%s_hull%d' % (name, k)
        modelio.write_hull_smd(os.path.join(OUT, rel_dir, hn + '.smd'), [pts])
        hull_names.append(hn)
    remaps = [(('stock_%s.vmat' % k[1:]) if k.startswith('~') else ('%s_%s.vmat' % (name, k)), v) for k, v in vmats.items()]
    # spec 'dynamic': only ever placed as a prop_dynamic the script moves -> model_archetype "" (a static_prop_model on a
    # prop_dynamic is what docs/BUILD.md warns gets DELETED by the map compile)
    dyn = spec.get('dynamic', False)
    txt = modelio.vmdl_text(name, rel_dir, meshes, remaps, hull_names, surface=spec.get('surface', 'default'),
                            lod_thresholds=spec.get('lod_thresholds'), entity='prop_dynamic' if dyn else '', single_lod=spec.get('single_lod'),
                            **({'archetype': ''} if dyn else {}))
    open(os.path.join(OUT, rel_dir, name + '.vmdl'), 'w', newline='\n').write(txt)
    if hfit is not None:
        # collision track (16 Dec 2026): convex pieces fitted to the drawn LOD0 (no invisible walls, open doorways and interiors,
        # nothing walk-through); the same call as `hull_fit.py fit <name>` on a built prop
        import hull_fit
        hull_fit.fit_model(os.path.join(OUT, rel_dir, name + '.vmdl'), addon=OUT, tol=hfit.get('tol', hull_fit.TOL),
                           max_hulls=hfit.get('max', hull_fit.MAX_HULLS), ground=hfit.get('ground'))
    lo, hi = m0.bounds()
    info = dict(model='%s/%s.vmdl' % (rel_dir, name), tris=[int(m.tri_count()) for m in lods], mins=lo.round(1).tolist(), maxs=hi.round(1).tolist())
    print('%s: %s tris %s  bounds %s..%s  %.1fs' % (name, info['model'], info['tris'], info['mins'], info['maxs'], time.time() - t0))
    if preview:
        os.makedirs(PREV, exist_ok=True)
        c = (lo + hi) / 2
        rad = float(np.linalg.norm(hi - lo)) * 1.3
        if cam: c, rad = cam.get('c', c), cam.get('r', rad)
        render.turntable(previews, c, rad, os.path.join(PREV, name + '.png'), n=4, elev=cam.get('elev', 22) if cam else 22)
    return info


def _skey(v, part):
    if isinstance(v, (list, tuple)):
        return v[(int(part) * 2654435761 >> 7) % len(v)]
    return v


def decal_shader(imgs):
    """decal charts: colour from the image projected over the quad, alpha (worn by noise) returned in the metal channel"""
    from noise import fbm
    def sh(ctx):
        col = np.zeros((ctx.n, 3), np.float32); a = np.zeros(ctx.n, np.float32)
        for p in np.unique(ctx.part):
            sel = ctx.part == p
            part = ctx.parts[p]; img = imgs[ctx.chart_info[ctx.chart[sel][0]]['decal']]
            d = ctx.P[sel] - part['decal_o']
            u = d @ part['decal_u'] / part['decal_s'][0]; v = d @ part['decal_v'] / part['decal_s'][1]
            H, W = img.shape[:2]
            px = np.clip((u * (W - 1)).astype(int), 0, W - 1); py = np.clip(((1 - v) * (H - 1)).astype(int), 0, H - 1)
            rgba = img[py, px]
            n = fbm(ctx.P[sel, 0] * 0.45, ctx.P[sel, 1] * 0.45, ctx.P[sel, 2] * 0.45, 3, seed=91)
            n2 = fbm(ctx.P[sel, 0] * 2.2, ctx.P[sel, 1] * 2.2, ctx.P[sel, 2] * 2.2, 2, seed=92)
            wear = np.clip((n + 0.8) / 0.3, 0, 1) * np.clip(0.85 + 0.6 * n2, 0, 1)
            a[sel] = rgba[:, 3] * wear
            col[sel] = rgba[:, :3] * (0.82 + 0.18 * np.clip(0.5 + n2, 0, 1))[:, None]
        return dict(color=col, rough=np.full(ctx.n, 0.72, np.float32), metal=a)
    return sh


def submesh(m, chart_ids):
    import geo
    sel = np.isin(m.FC, chart_ids)
    s = geo.Mesh()
    used = np.unique(m.F[sel].ravel())
    remap = -np.ones(len(m.V), np.int64); remap[used] = np.arange(len(used))
    s.V, s.N, s.T = m.V[used], m.N[used], m.T[used]
    s.F = remap[m.F[sel]]
    cmap = {c: k for k, c in enumerate(chart_ids)}
    s.FC = np.array([cmap[c] for c in m.FC[sel]], np.int64)
    s.charts = [m.charts[c] for c in chart_ids]
    s.parts = m.parts; s.FP = m.FP[sel]
    return s


_STOCK_PREV = {}


def stock_preview(m, fsel, fuv, key):
    """(mesh, uv, textures) for the turntable: stock faces unshared so each corner keeps its own uv"""
    import geo
    if key not in _STOCK_PREV:
        nrm = rough = alpha = None
        p = os.path.join(HERE, CONF['stock_preview_dir'], key + '.png') if 'stock_preview_dir' in CONF else \
            os.path.join(os.environ.get('STOCK_PREVIEW_DIR', os.path.join(__import__('tempfile').gettempdir(), 'stockprev')), key + '.png')
        try:
            if not os.path.exists(p) or stock.STOCK[key]['vmat'] in stock.GENERATORS:
                import vtexread as V
                os.makedirs(os.path.dirname(p), exist_ok=True)
                vm = stock.STOCK[key]['vmat']
                if os.path.exists(os.path.join(OUT, vm)):   # our own exported copy; otherwise read the game's from the VPK
                    import re
                    txt = open(os.path.join(OUT, vm)).read()
                    tc = re.search(r'TextureColor "([^"]+)"', txt).group(1)
                    tn = re.search(r'g_vColorTint "\[([\d. ]+)\]"', txt)
                    src = Image.open(os.path.join(OUT, tc)).convert('RGB')
                    im = np.asarray(src.resize((min(1024, src.size[0]), min(1024, src.size[1]))), np.float32)
                    if tn: im = im * np.array([float(v) for v in tn.group(1).split()[:3]])
                    Image.fromarray(im.clip(0, 255).astype(np.uint8)).save(p)
                    tnm = re.search(r'TextureNormal "([^"]+)"', txt)
                    if tnm and os.path.isfile(os.path.join(OUT, tnm.group(1))):   # our PNG normals: tangent-space RGB (OpenGL)
                        a = np.asarray(Image.open(os.path.join(OUT, tnm.group(1))).convert('RGB').resize(im.shape[1::-1]), np.float32) / 127.5 - 1
                        np.save(p[:-4] + '_n.npy', a.astype(np.float32))
                else:
                    refs = V.refs(V.vpk_read(vm + '_c'))
                    r = [x for x in refs if '_color' in x][0]
                    V.decode_vtex(V.vpk_read(r + '_c'), 1).save(p)      # RGBA: alpha = translucency of alpha-tested materials
                    nr = [x for x in refs if '_normal' in x or '_nrm' in x]
                    if nr: V.decode_vtex(V.vpk_read(nr[0] + '_c'), 1).convert('RGBA').save(p[:-4] + '_n.png')
            im = Image.open(p)
            col = np.asarray(im.convert('RGB'), np.float32) / 255.0
            if stock.STOCK[key].get('alpha') and im.mode == 'RGBA':
                alpha = np.asarray(im, np.float32)[..., 3] / 255.0
            if os.path.exists(p[:-4] + '_n.npy'):
                nrm = np.load(p[:-4] + '_n.npy')
                if nrm.shape[:2] != col.shape[:2]: nrm = None
            elif os.path.exists(p[:-4] + '_n.png'):
                # CS2 compiled normal maps: hemi-octahedral normal in RG (OpenGL, +Y up the image), roughness in B (checked
                # 13 Nov 2026 against de_ancient height maps: hemi-oct correlates 0.50/0.45 with the height gradient, plain xy 0.37/0.31)
                a = np.asarray(Image.open(p[:-4] + '_n.png').convert('RGBA').resize(col.shape[1::-1]), np.float32) / 255.0
                x, y = a[..., 0] * 2 - 1, a[..., 1] * 2 - 1
                tx, ty = (x + y) / 2, (x - y) / 2
                nz = 1 - np.abs(tx) - np.abs(ty)
                nrm = np.stack([tx, ty, nz], -1); nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
                rough = a[..., 2]
        except Exception as ex:      # no exported copy and no VPK access: grey stand-in, say why
            print('preview: %s shown grey (%s: %s)' % (key, type(ex).__name__, ex))
            col = np.full((4, 4, 3), 0.5)
        h, w = col.shape[:2]
        _STOCK_PREV[key] = dict(color=col, normal=nrm if nrm is not None else np.tile([0, 0, 1.0], (h, w, 1)),
                                rough=rough if rough is not None else np.full((h, w), 0.8), ao=np.ones((h, w)), metal=np.zeros((h, w)))
        if alpha is not None: _STOCK_PREV[key]['alpha'] = alpha
    F = m.F[fsel]
    s = geo.Mesh(); s.V = m.V[F].reshape(-1, 3); s.N = m.N[F].reshape(-1, 3); s.T = np.zeros((len(s.V), 2))
    s.F = np.arange(len(s.V)).reshape(-1, 3)
    return s, fuv.reshape(-1, 2), _STOCK_PREV[key]


def write_multi_smd(path, mesh, uv, groups):
    """uv: per vertex (nv,2) or per face corner (nf,3,2)"""
    V, N = mesh.V, mesh.N
    if uv.ndim == 2: uv = uv[mesh.F]
    lines = ["version 1", "nodes", '0 "root" -1', "end", "skeleton", "time 0", "0 0 0 0 0 0 0", "end", "triangles"]
    fmt = "0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f"
    # zero-area triangles (welded slivers of the generators) add nothing and fail the prop lint: leave them out
    A = np.linalg.norm(np.cross(V[mesh.F[:, 1]] - V[mesh.F[:, 0]], V[mesh.F[:, 2]] - V[mesh.F[:, 0]]), axis=1) / 2 if len(mesh.F) else np.zeros(0)
    live = A >= 1e-6
    for matname, fsel in groups:
        fsel = np.asarray(fsel) & live
        for f, fu in zip(mesh.F[fsel], uv[fsel]):
            lines.append(matname)
            for i, t in zip(f, fu):
                x, y, z = V[i]; nx, ny, nz = N[i]
                lines.append(fmt % (y, -x, z, ny, -nx, nz, t[0], 1 - t[1]))
    lines.append("end")
    open(path, 'w', newline='\n').write("\n".join(lines) + "\n")
