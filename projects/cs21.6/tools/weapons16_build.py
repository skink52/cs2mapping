"""Builds CS2 weapon models from the 1.6 guns (tools/weapons16.py GLBs), each rigged to the stock CS2 weapon it replaces, with the
weapon builder (tools/weapons/build_weapon.py, trenchwarfare docs/weapons_handover.md). Instead of a hand-made config per gun,
the fit is found automatically:

  scale + position  the 1.6 gun's side silhouette (x-z) is fitted to the stock gun's: scale from 0.75 to 1.35 of the length ratio,
                    then the offset with the best overlap (IoU, found by FFT correlation); centred sideways on the stock gun.
                    The handover's lesson: match the in-game-verified stock model's bounds, so the grip lands on the hand bone.
  moving parts      by 1.6 texture name: magazine / clip / ammo box -> the stock magazine bone (and the separate mag model that
                    drops on reload), slide -> slide, bolt -> bolt. Everything else is rigid on weapon_offset.
  bore              the muzzle attachment goes on the axis through the fitted stock gun's bore (its weapon_offset y, z at the
                    front of the barrel, from the stock mesh).

usage: python -I tools/weapons16_build.py <weapons16 dir> <stock dir (flat: weapon_*.vmdl + dmx)> <out dir> [--only ak47,glock18]
  writes <out>/models/weapons/cs16/<gun>/..., <out>/materials/models/weapons/cs16/<gun>/..., <out>/<gun>_fit.png (side view,
  stock in blue, 1.6 in orange), <out>/weapons16_build.json (scale, offset, IoU, parts per gun) and <out>/weapons16_models.json
  ({weapon class: vmdl}, for tools/weapons_vdata.py --models; tools/build_all.sh copies the models into each addon).
The dual Berettas (elite: two guns on one model with _l / _r bones) and the knife, grenades and C4 (no magazine model, different
skeletons) are not built here.
"""
import os, sys, re, json, argparse
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
WB = os.path.join(HERE, '..', '..', '..', 'tools', 'weapons')
sys.path.insert(0, WB)
import glbmesh, dmx, fbxmesh                                     # noqa: E402
import build_weapon as BW                                        # noqa: E402

GUNS = ['ak47', 'm4a1', 'aug', 'sg552', 'famas', 'galil', 'awp', 'scout', 'g3sg1', 'sg550', 'm249', 'm3', 'xm1014', 'mp5', 'tmp',
        'mac10', 'ump45', 'p90', 'glock18', 'usp', 'p228', 'deagle', 'fiveseven']
# CS2 guns with no 1.6 counterpart, built from a 1.6 gun: {name: (1.6 gun, stock model base, 1.6 texture parts left out)}
# the P2000 (a CT's inventory pistol in place of the USP-S): the 1.6 USP without its silencer (skink52, 6 Dec 2026)
EXTRA = {'p2000': ('usp', 'weapon_pist_hkp2000', ('silencer',))}
RES = 0.1          # silhouette raster: units per pixel


def stock_parts(base):
    """'weapon_rif_ak47' -> ('weapon_rif', 'ak47')"""
    m = re.match(r'(weapon_[a-z]+)_(.+)$', base)
    return m.group(1), m.group(2)


def stock_mesh(path, wo):
    h, els = dmx.read(path)
    mesh = [e for e in els if e.type == 'DmeMesh'][0]
    cs = mesh['currentState']
    P = np.array(cs['position$0'].items, float) - wo
    pidx = np.array(cs['position$0Indices'].items)
    tris = []
    for fs in mesh['faceSets'].items:
        poly = []
        for c in fs['faces'].items:
            if c < 0:
                for k in range(1, len(poly) - 1): tris.append([poly[0], poly[k], poly[k + 1]])
                poly = []
            else: poly.append(int(pidx[c]))
    return P, np.array(tris)


def raster(P, F, lo, shape, ax=(0, 2)):
    img = Image.new('L', (shape[1], shape[0]), 0); d = ImageDraw.Draw(img)
    for t in F:
        d.polygon([((P[i, ax[0]] - lo[0]) / RES, shape[0] - (P[i, ax[1]] - lo[1]) / RES) for i in t], fill=255)
    return np.array(img) > 0


def best_shift(a, b):
    """offset (dy, dx) in pixels moving mask b onto mask a with the best IoU, by FFT cross-correlation"""
    H, W = a.shape[0] + b.shape[0], a.shape[1] + b.shape[1]
    fa = np.fft.rfft2(a.astype(float), (H, W)); fb = np.fft.rfft2(b[::-1, ::-1].astype(float), (H, W))
    inter = np.fft.irfft2(fa * fb, (H, W))
    iou = inter / np.maximum(1, a.sum() + b.sum() - inter)
    k = np.unravel_index(np.argmax(iou), iou.shape)
    return k[0] - (b.shape[0] - 1), k[1] - (b.shape[1] - 1), float(iou[k])


def fit(gun, glb, base, stock_dir, leave=()):
    prefix, stock = stock_parts(base)
    tmpl = open(os.path.join(stock_dir, '%s_%s.vmdl' % (prefix, stock))).read()
    bones = BW.parse_skeleton(tmpl)
    wo = np.array([b[1] for b in bones if b[0] == 'weapon'][0])
    body = next(os.path.join(stock_dir, f) for f in sorted(os.listdir(stock_dir)) if f.startswith('%s_%s_body_hd' % (prefix, stock)) and f.endswith('.dmx'))
    SP, SF = stock_mesh(body, wo)
    g, gb, parts = glbmesh.load(glb, 1 / 39.3701, 'xzY', parts=True)
    for i, p in enumerate(parts): p.index = i
    mats = g.get('materials', [])
    left = [p.index for p in parts if p.material is not None and p.material < len(mats) and mats[p.material].get('name') in leave]
    parts = [p for p in parts if p.index not in left]
    GP = np.vstack([p.V for p in parts]); off = 0; GF = []
    for p in parts: GF.append(p.F + off); off += len(p.V)
    GF = np.vstack(GF)
    U = GP[np.unique(GF)]          # the vertices faces use (each glTF part carries the whole gun's vertex list: a part left out still counted)
    L16 = np.ptp(U[:, 0]); Ls = np.ptp(SP[:, 0])
    pad = 4.0
    slo = SP.min(0) - pad; shi = SP.max(0) + pad
    sshape = (int((shi[2] - slo[2]) / RES) + 1, int((shi[0] - slo[0]) / RES) + 1)
    smask = raster(SP, SF, (slo[0], slo[2]), sshape)
    best = None
    for k in np.linspace(0.75, 1.35, 25):
        s = k * Ls / L16
        Q = (GP - U.min(0)) * s
        qshape = (int(np.ptp(U[:, 2]) * s / RES) + 2, int(np.ptp(U[:, 0]) * s / RES) + 2)
        qmask = raster(Q, GF, (0, 0), qshape)
        dy, dx, iou = best_shift(smask, qmask)
        if best is None or iou > best[0]: best = (iou, s, dy, dx, qshape)
    iou, s, dy, dx, qshape = best
    # mesh (scaled) x0 -> stock raster column dx; mesh z-top -> stock raster row dy
    tx = slo[0] + dx * RES - U[:, 0].min() * s
    tz = (slo[2] + (sshape[0] - dy - qshape[0]) * RES) - U[:, 2].min() * s
    # bore: stock mesh near the muzzle end (front 6 %), centre of its y and z there
    front = SP[SP[:, 0] > SP[:, 0].max() - 0.06 * Ls]
    bore = [float(np.median(front[:, 1])), float(np.median(front[:, 2]))]
    # sideways: the 1.6 gun's middle on the stock bore's plane (the stock box can hold side parts: the XM1014's shells)
    ty = bore[0] - (U[:, 1].min() + U[:, 1].max()) / 2 * s
    shift = np.array([tx, ty, tz])
    # the stock magazine's place (its mag model hangs from the clip / magazine bone), in weapon_offset space
    magreg = None
    magbone = next((b for b in ('clip', 'magazine', 'mag', 'ammobox') if b in [x[0] for x in bones]), None)
    mf = os.path.join(stock_dir, '%s_%s_mag_mag.dmx' % (prefix, stock))
    if magbone and os.path.exists(mf):
        org = np.array([b[1] for b in bones if b[0] == magbone][0])
        MP, _ = stock_mesh(mf, -org)
        magreg = (MP.min(0), MP.max(0))
    return dict(left=left, prefix=prefix, stock=stock, scale=float(s), shift=shift, iou=iou, bore=bore, parts=parts, g=g, bones=[b[0] for b in bones],
                SP=SP, SF=SF, GP=GP, GF=GF, magreg=magreg)


def component_rules(f):
    """rules for the builder, by connected piece of each glTF part (mesh coordinates, scaled):
    drop  pieces lying wholly outside the stock gun's box (+2 u), or small ones (<= 120 points) centred outside it: parts the
          1.6 idle pose parks away (the M3's spare shell under the stock)
    mag   (guns whose magazine has no texture of its own) pieces whose box sits inside the stock magazine's box (+0.6 u) along and
          up and down, and whose middle is within 1.2 u of it sideways: the 1.6 mags sit up to ~1 u off the stock bore plane (the
          Galil's and MAC-10's were missed with the sideways test as strict as the others, 5 Dec 2026)"""
    rules = []
    lo, hi = f['SP'].min(0) - 2, f['SP'].max(0) + 2
    for p in f['parts']:
        comp = fbxmesh.components(p.V, p.F)
        for c in np.unique(comp):
            V = p.V[np.unique(p.F[comp == c])] * f['scale']
            W = V + f['shift']
            a, b = V.min(0) - 0.01, V.max(0) + 0.01
            box = [float(a[0]), float(b[0]), float(a[1]), float(b[1]), float(a[2]), float(b[2])]
            ctr = (W.min(0) + W.max(0)) / 2
            if (W.max(0) < lo).any() or (W.min(0) > hi).any() or (len(W) <= 120 and ((ctr < lo + 2).any() or (ctr > hi - 2).any())):
                rules.append({'part': p.index, 'mode': 'components', 'box': box, 'drop': True}); continue
            if f['magreg'] is not None and f.get('auto_mag'):
                mlo, mhi = f['magreg'][0] - 0.6, f['magreg'][1] + 0.6
                yc = (W[:, 1].min() + W[:, 1].max()) / 2
                inxz = (W.min(0)[[0, 2]] >= mlo[[0, 2]]).all() and (W.max(0)[[0, 2]] <= mhi[[0, 2]]).all()
                if inxz and mlo[1] - 0.6 <= yc <= mhi[1] + 0.6 and len(W) >= 8:
                    rules.append({'part': p.index, 'mode': 'components', 'box': box, 'bone': 'mag', 'mag': True})
    return rules


def in_mag_box(f, W):
    """a piece (weapon_offset coordinates) inside the stock magazine's box (+0.6 u) along and up / down, its middle within 1.2 u sideways"""
    mlo, mhi = f['magreg'][0] - 0.6, f['magreg'][1] + 0.6
    yc = (W[:, 1].min() + W[:, 1].max()) / 2
    return bool((W.min(0)[[0, 2]] >= mlo[[0, 2]]).all() and (W.max(0)[[0, 2]] <= mhi[[0, 2]]).all() and mlo[1] - 0.6 <= yc <= mhi[1] + 0.6)


def mag_pieces(f, p):
    """the connected pieces of a magazine-textured part, as builder rule boxes: (inside the stock mag's box, outside it)"""
    if f['magreg'] is None: return [], []
    comp = fbxmesh.components(p.V, p.F)
    ins, outs = [], []
    for c in np.unique(comp):
        V = p.V[np.unique(p.F[comp == c])] * f['scale']
        a, b = V.min(0) - 0.01, V.max(0) + 0.01
        box = [float(a[0]), float(b[0]), float(a[1]), float(b[1]), float(a[2]), float(b[2])]
        (ins if in_mag_box(f, V + f['shift']) else outs).append(box)
    return ins, outs


def open_edges(parts):
    """share of mesh edges (positions welded) used by one triangle only: ~0 for a closed model, 0.36 for the Galil"""
    from collections import Counter
    tot = bnd = 0
    for p in parts:
        key = {}; idx = np.array([key.setdefault(tuple(np.round(v, 4)), len(key)) for v in p.V])
        E = Counter(tuple(sorted(e)) for t in idx[p.F] for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
        tot += len(E); bnd += sum(1 for v in E.values() if v == 1)
    return bnd / max(1, tot)


def part_bone(name, bones):
    n = name.lower()
    magbone = next((b for b in ('clip', 'magazine', 'mag', 'ammobox') if b in bones), None)
    if magbone and re.search(r'mag|clip|ammobox|ammo_box', n) and 'handle' not in n: return 'mag'
    if 'slide' in n and 'slide' in bones: return 'slide'
    if 'silencer' in n and 'silencer' in bones: return 'silencer'
    if 'bolt' in n:
        for b in ('bolt', 'bolt_action'):
            if b in bones: return b
    return None


def weapon_class(base):
    """stock model base -> weapon entity class: 'weapon_rif_ak47' -> 'weapon_ak47' (the Glock's model is glock18, its class glock)"""
    name = stock_parts(base)[1]
    return 'weapon_' + {'glock18': 'glock'}.get(name, name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('w16'); ap.add_argument('stock'); ap.add_argument('out'); ap.add_argument('--only')
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.w16, 'weapons16.json')))
    BW.STOCK = a.stock
    guns = a.only.split(',') if a.only else GUNS + list(EXTRA)
    report = {}
    os.makedirs(a.out, exist_ok=True)
    for gun in guns:
        src, base, leave = EXTRA[gun] if gun in EXTRA else (gun, meta[gun]['stock_base'], ())
        f = fit(gun, os.path.join(a.w16, src + '.glb'), base, a.stock, leave)
        # glTF material names -> bones
        mats = f['g'].get('materials', [])
        pbi, mag, drop = {}, [], list(f['left'])
        for p in f['parts']:
            mname = (mats[p.material].get('name') if p.material is not None and p.material < len(mats) else '') or ''
            b = part_bone(mname, f['bones'])
            if b == 'mag': mag.append(p.index)
            elif b: pbi[str(p.index)] = b
        f['auto_mag'] = not mag
        rules = component_rules(f)
        # a magazine texture can cover other pieces too (the AUG's: two by the scope and handle, one at the front grip; the M4A1's:
        # two on the receiver), which then left with the mag on reload (skink52, 6 Dec 2026): only the pieces in the stock mag's box move
        for i in list(mag):
            p = next(q for q in f['parts'] if q.index == i)
            inside, outside = mag_pieces(f, p)
            if outside and inside:
                mag.remove(i)
                rules += [{'part': i, 'mode': 'components', 'box': bx, 'bone': 'mag', 'mag': True} for bx in inside]
        # one-sided 1.6 meshes (the Galil and FAMAS model only the side 1.6 showed): every face is doubled, reversed. The vmat flag
        # F_RENDER_BACKFACES compiled but the Galil's open side stayed see-through in game (skink52, 6 Dec 2026)
        backfaces = open_edges(f['parts']) > 0.2
        cfg = {'name': 'cs16_' + gun, 'sub': 'models/weapons/cs16/' + gun, 'out': a.out, 'glb': os.path.join(a.w16, src + '.glb'), 'drop_parts': drop,
               'scale': f['scale'] / 39.3701, 'axes': 'xzY', 'stock': f['stock'], 'stock_prefix': f['prefix'],
               'shift_wo': [round(float(x), 4) for x in f['shift']], 'bore_wo': [round(x, 4) for x in f['bore']],
               'part_bone_idx': pbi, 'mag_parts': mag, 'rules': rules, 'texsize': 512, 'source': meta[src]['source'], 'double_sided': backfaces}
        if backfaces:   # and the side 1.6 never modelled: mirrored across the gun's centre plane (the muzzle's middle; skink52, 6 Dec 2026:
            # with the faces doubled the Galil still showed the inside of its far wall)
            Q = f['GP'][np.unique(f['GF'])] * f['scale']; L = np.ptp(Q[:, 0])
            cfg['mirror_missing'] = {'plane_y': round(float(np.median(Q[Q[:, 0] > Q[:, 0].max() - 0.06 * L][:, 1])), 4), 'band': 0.75, 'mode': 'coverage'}   # coverage: the FAMAS's slanted handguard (6 Dec 2026)
        json.dump(cfg, open(os.path.join(a.out, 'cs16_%s.json' % gun), 'w'), indent=1)
        print('== %s -> %s_%s  scale %.3f  IoU %.3f  mag parts %s  other %s  mag pieces %d  dropped pieces %d%s' % (gun, f['prefix'], f['stock'],
              f['scale'], f['iou'], mag, pbi, sum(1 for r in rules if r.get('mag')), sum(1 for r in rules if r.get('drop')),
              '  back faces' if backfaces else ''), flush=True)
        BW.build(cfg)
        # fit picture: stock (blue) and the fitted 1.6 gun (orange), side view
        Q = f['GP'] * f['scale'] + f['shift']; QU = Q[np.unique(f['GF'])]
        lo = np.minimum(f['SP'].min(0), QU.min(0)) - 1; hi = np.maximum(f['SP'].max(0), QU.max(0)) + 1
        sc = 20; W, H = int((hi[0] - lo[0]) * sc), int((hi[2] - lo[2]) * sc)
        im = Image.new('RGB', (W, H), (24, 24, 28)); d = ImageDraw.Draw(im, 'RGBA')
        for P, F, col in ((f['SP'], f['SF'], (80, 130, 255, 90)), (Q, f['GF'], (255, 160, 40, 110))):
            for t in F: d.polygon([((P[i, 0] - lo[0]) * sc, H - (P[i, 2] - lo[2]) * sc) for i in t], fill=col)
        d.text((6, 6), '%s on %s  IoU %.2f  scale %.2f' % (gun, base, f['iou'], f['scale']), fill=(255, 255, 255))
        im.save(os.path.join(a.out, '%s_fit.png' % gun))
        report[gun] = {'stock': base, 'scale': round(f['scale'], 4), 'iou': round(f['iou'], 3), 'shift_wo': cfg['shift_wo'],
                       'bore_wo': cfg['bore_wo'], 'mag_parts': len(mag), 'moving': pbi,
                       'auto_mag_pieces': sum(1 for r in rules if r.get('mag')), 'dropped_pieces': sum(1 for r in rules if r.get('drop'))}
    old = os.path.join(a.out, 'weapons16_build.json')
    if a.only and os.path.exists(old): report = dict(json.load(open(old)), **report)
    json.dump(report, open(old, 'w'), indent=1)
    models = {weapon_class(r['stock']): 'models/weapons/cs16/%s/cs16_%s.vmdl' % (g, g) for g, r in report.items()}
    items = os.path.join(a.out, 'items_models.json')            # tools/items_build.py: elites, grenades, C4, default knives
    if os.path.exists(items): models.update(json.load(open(items)))
    json.dump(models, open(os.path.join(a.out, 'weapons16_models.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
