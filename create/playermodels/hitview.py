"""Hit box overlay: a converted player model posed by CS2's own clips (cs2view.py) with its vmdl's HitboxCapsules drawn over it,
each capsule carried by the joint it hangs from (shadow models: the gm_ / gmL_ joints, as the server evaluates them). Per pose it
also measures the fit: share of the visible body's vertices outside every capsule (shots that would pass through), per hit group.
The stock agent (template) gives the baseline: its own numbers are what "accurate" means.

usage: python -I hitview.py <content addon> <out dir> --models a,b [--stock] [--cpu]
       writes <out>/<slug>_hit.png (columns: poses; rows: front, side) and <out>/hitfit.json
"""
import json, os, re, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs2view as cv
import dmx9, hitboxes
from fpview import joints, meshes

COL = {'head': (255, 40, 40), 'neck': (255, 120, 40), 'chest': (255, 200, 0), 'stomach': (200, 255, 0),
       'arms': (0, 220, 255), 'legs': (60, 255, 120), None: (255, 0, 255)}
NPOSE = 3


def group(j):
    for p in ('gmL_', 'gm_', 'gmJ_', 'gmH_'):
        if j.startswith(p): j = j[len(p):]; break
    return hitboxes.group_of(j)


def world_caps(caps, B, par, pose):
    """capsules in posed world space: bone-space points -> bind world (B) -> posed (skin transform of that joint)"""
    S = cv.skin_transforms(B, par, pose)
    low = {j.lower(): j for j in B}          # the vmdl names limb bones in lower case (leg_upper_l), the DMX as leg_upper_L
    out = []
    for name, bone, p0, p1, r in caps:
        bone = bone if bone in B else low.get(bone.lower())
        if bone is None: print('   no joint for capsule', name, flush=True); continue
        Rb, tb = B[bone]; A, b = S[bone]
        out.append((name, bone, A @ (Rb @ p0 + tb) + b, A @ (Rb @ p1 + tb) + b, r))
    return out


def miss(parts, pose, wc):
    """per group: share of posed vertices outside every capsule (0.5 u grace), by each vertex's heaviest joint"""
    res, tot = {}, {}
    for part in parts:
        dm, P, N, UV, ids, wt, jl, fs = part
        Q = cv.posed(part, pose)[0]
        inside = np.zeros(len(Q), bool)
        for _, _, a, b, r in wc: inside |= hitboxes.seg_dist(Q, a, b) <= r + 0.5
        top = np.array([jl[i] for i in ids[np.arange(len(ids)), wt.argmax(1)]], object)
        g = np.array([group(j) for j in top], object)
        for k in set(g):
            if k is None: continue
            s = g == k; res[k] = res.get(k, 0) + int((~inside[s]).sum()); tot[k] = tot.get(k, 0) + int(s.sum())
    out = {k: round(res[k] / tot[k], 3) for k in tot if tot[k] > 20}
    n = sum(tot.values()); out['all'] = round(sum(res.values()) / max(n, 1), 3)
    return out


def overlay(img, wc, pose_centre, yaw, scale):
    a = np.radians(yaw); fwd = np.array([np.cos(a), np.sin(a), 0.0]); right = np.cross(fwd, [0.0, 0.0, 1.0])
    W, H = img.size
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pr = lambda p: (W / 2 + ((p - pose_centre) @ right) * scale, H * .52 - (p - pose_centre)[2] * scale)
    order = sorted(wc, key=lambda c: -(((c[2] + c[3]) / 2 - pose_centre) @ fwd))      # far first
    for name, bone, p0, p1, r in order:
        c = COL[group(bone)]; (x0, y0), (x1, y1) = pr(p0), pr(p1); rr = r * scale
        poly = []
        dx, dy = x1 - x0, y1 - y0; L = max(np.hypot(dx, dy), 1e-6); nx, ny = -dy / L * rr, dx / L * rr
        fill = c + (38,); line = c + (230,)
        d.ellipse((x0 - rr, y0 - rr, x0 + rr, y0 + rr), fill=fill); d.ellipse((x1 - rr, y1 - rr, x1 + rr, y1 + rr), fill=fill)
        if L > 1e-3: d.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], fill=fill)
        d.arc((x0 - rr, y0 - rr, x0 + rr, y0 + rr), 0, 360, fill=line); d.arc((x1 - rr, y1 - rr, x1 + rr, y1 + rr), 0, 360, fill=line)
        if L > 1e-3:
            d.line([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny)], fill=line); d.line([(x0 - nx, y0 - ny), (x1 - nx, y1 - ny)], fill=line)
    return Image.alpha_composite(img.convert('RGBA'), lay).convert('RGB')


def render(label, parts, B, par, caps, poses, out):
    cv._G['cz'] = 36.0; cv._G['fit'] = 1.0
    scale = cv.TH / 92.0
    cols, fits = [], {}
    for name, pose in poses:
        pp = cv.posed_all(parts, pose)
        root = pose.get('pelvis', (None, np.concatenate([q for q, *_ in pp]).mean(0)))[1]
        centre = np.array([root[0], root[1], 36.0])
        wc = world_caps(caps, B, par, pose)
        fits[name] = miss(parts, pose, wc)
        tiles = [overlay(cv.tile(pp, cv.VIEWS[v], centre, scale), wc, centre, cv.VIEWS[v], scale) for v in ('front', 'side')]
        cols.append((name, tiles))
    TW, TH = cv.TW, cv.TH
    im = Image.new('RGB', (TW * len(cols) + 4 * (len(cols) - 1), 30 + TH * 2 + 4), cv.BG); dr = ImageDraw.Draw(im)
    dr.text((4, 2), label, fill=(230, 230, 230))
    for k, (name, tiles) in enumerate(cols):
        for r, t in enumerate(tiles): im.paste(t, (k * (TW + 4), 30 + r * (TH + 4)))
        f = fits[name]
        dr.text((k * (TW + 4) + 4, 16), '%s  outside: %.0f%% (head %.0f%%)' % (name, f['all'] * 100, f.get('head', 0) * 100), fill=(255, 230, 150))
    im.save(out)
    return fits


def model(addon, slug, poses, out):
    body = cv.body_path(addon, slug); vm = body.replace('_body.dmx', '.vmdl')
    dm = dmx9.DMX.load(body)
    parts = [meshes(body, addon, None, k) for k in range(len([e for e in dm.elements if e.type == 'DmeMesh']))]
    sj = body.replace('_body.dmx', '_shadow.json')
    cv._G['left'] = json.load(open(sj)).get('left_shares', {}) if os.path.exists(sj) else {}
    cv._G['jig'] = cv.jiggle_limits(vm); cv._G['sim'] = None; cv._G['jigM'] = None; cv._G['move'] = False
    B, par = joints(dm)
    caps = hitboxes.capsules(open(vm, encoding='utf-8').read())
    return render('%s - hit boxes (%d capsules) on CS2\'s poses; colour = hit group' % (slug, len(caps)), parts, B, par, caps, poses,
                  os.path.join(out, slug + '_hit.png'))


def stock(addon, poses, out):
    tpl = os.environ.get('PM_TEMPLATE', r'C:\source1\playermodels\template')
    f = next(os.path.join(tpl, x) for x in os.listdir(tpl) if x.endswith('_thirdperson_body.dmx'))
    vm = next(os.path.join(tpl, x) for x in os.listdir(tpl) if x.endswith('.vmdl'))
    dm = dmx9.DMX.load(f); grey = (np.array([[[150, 150, 150, 255]]], np.uint8), None, False)
    parts = [meshes(f, addon, grey, k) for k in range(len([e for e in dm.elements if e.type == 'DmeMesh']))]
    cv._G['left'] = {}; cv._G['jig'] = {}; cv._G['sim'] = None; cv._G['jigM'] = None; cv._G['move'] = False
    B, par = joints(dm)
    caps = hitboxes.capsules(open(vm, encoding='utf-8').read())
    return render('stock agent (template) - baseline', parts, B, par, caps, poses, os.path.join(out, 'stock_hit.png'))


def main():
    a = sys.argv[1:]
    if len(a) < 2: print(__doc__); sys.exit(2)
    addon, out = a[0], a[1]; os.makedirs(out, exist_ok=True)
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    cv.TW, cv.TH = int(cv.TW * 1.5), int(cv.TH * 1.5)     # bigger tiles than cs2view's: the capsules need room
    poses = cv.load_poses()[:NPOSE]
    cv.init(poses, ('front', 'side'), '--cpu' not in a)
    res = {}
    if '--stock' in a: res['_stock'] = stock(addon, poses, out); print('stock', res['_stock']['rifle idle'], flush=True)
    for s in [x for x in (opt('--models') or '').split(',') if x]:
        try: res[s] = model(addon, s, poses, out); print(s, res[s]['rifle idle'], flush=True)
        except Exception as e: res[s] = {'error': repr(e)[:300]}; print('FAILED', s, repr(e)[:300], flush=True)
    json.dump(res, open(os.path.join(out, 'hitfit.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
