"""Offline preview of a .vmap: the map drawn from its source in seconds, without compiling or opening CS2.

  python preview3d.py <map.vmap> <out.png> [--view top | --eye x,y,z --ang pitch,yaw] [--box x0,y0,x1,y1] [--size 960x540]
                      [--no-props] [--no-tools] [--no-cache]
  With no --view / --eye: a contact sheet of a top view and four views from the corners of the map (or --box).

A colour per material (by words in its name: grass, dirt, rock, brick, wood, metal, water, glass, sand ...; anything
else a steady colour from the name), a fixed sun, dark outlines where objects meet; props as boxes the size of their
model (stock props from data/stock_prop_facts.jsonl; addon models only if faceindex knows their bounds), plants as
green see-through boxes (one pixel in four). Tool faces (clips, triggers, nodraw, sky) are pink and see-through-ish, or left out with --no-tools.
Perspective views use the game's field of view (90 degrees at 4:3, widened for wider pictures); --eye is the eye
position (getpos prints the eye: feet + 64). It shows gaps, slabs, buried or floating pieces and overlaps before a
build; light, textures and real model shapes are the game's job.

Idea from cs2-map-mcp's preview3d.py (github.com/Rmgs123/cs2-map-mcp v1.5.1, MIT); written fresh on numpy + Pillow
over skink52's faceindex.py. Written by Claude (AI); not hand-written.
"""
import argparse, hashlib, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import faceindex as FI

SIZE = (960, 540)
NEAR = 4.0
SKY_TOP, SKY_LOW = np.array((118, 160, 214), float), np.array((198, 216, 232), float)
SUN = np.array((0.45, 0.3, 0.84)); SUN /= np.linalg.norm(SUN)
WORDS = (
    (('toolsskybox', 'skybox', 'moondome', 'sky'), (150, 185, 225)),
    (('clip', 'nodraw', 'trigger', 'tools'), (235, 110, 200)),
    (('water', 'river', 'sea', 'pond', 'swamp'), (70, 120, 150)),
    (('glass', 'window', 'pane'), (150, 190, 205)),
    (('grass', 'lawn', 'foliage', 'moss', 'hedge', 'leaf', 'leaves', 'jungle'), (96, 128, 64)),
    (('mud', 'dirt', 'soil', 'earth', 'ground', 'trench'), (122, 100, 74)),
    (('sand', 'desert', 'dune', 'beach'), (196, 172, 124)),
    (('rock', 'cliff', 'stone', 'boulder', 'gravel'), (128, 124, 116)),
    (('brick',), (150, 82, 62)),
    (('plaster', 'stucco', 'wall'), (196, 184, 160)),
    (('concrete', 'cement', 'asphalt', 'road', 'pavement', 'tarmac'), (122, 122, 120)),
    (('wood', 'plank', 'timber', 'log', 'bark'), (128, 92, 58)),
    (('metal', 'steel', 'iron', 'rust', 'corrugated', 'tin'), (108, 112, 118)),
    (('roof', 'tile', 'shingle'), (140, 76, 58)),
    (('sandbag', 'burlap', 'canvas', 'tarp', 'fabric', 'cloth'), (150, 136, 100)),
    (('snow', 'ice'), (232, 236, 240)),
    (('lava', 'emissive', 'neon', 'light', 'glow'), (240, 200, 90)),
    (('dev', 'grid', 'reflectivity'), (176, 176, 176)),
)
PLANT = ('foliage', 'tree', 'bush', 'grass', 'fern', 'palm', 'banyan', 'plant', 'shrub', 'hedge', 'vine', 'reed', 'leaf')


def name_color(material):
    low = str(material).lower()
    base = os.path.basename(low)
    for words, rgb in WORDS:
        if any(w in base for w in words): return rgb
    for words, rgb in WORDS[4:]:
        if any(w in low for w in words): return rgb
    h = hashlib.md5(low.encode()).digest()
    return (90 + h[0] % 120, 90 + h[1] % 120, 90 + h[2] % 120)


def _axes(ang):
    p, y = math.radians(ang[0]), math.radians(ang[1])
    fwd = np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), -math.sin(p)))
    right = np.array((math.sin(y), -math.cos(y), 0.0))
    up = np.cross(right, fwd)
    return fwd, right, up


def _box_tris(lo, hi):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    q = ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    return [t for a, b, cc, d in q for t in ((c[a], c[b], c[cc]), (c[a], c[cc], c[d]))]


class Geometry:
    """triangles, a base colour and an owner id per triangle (meshes + prop boxes)"""
    def __init__(s, sc, props=True, tools=True, box=None):
        keep = np.ones(len(sc.tris), bool)
        if not tools: keep &= (sc.flags & FI.TOOL) == 0
        if box is not None:
            lo, hi = sc.tris.min(axis=1), sc.tris.max(axis=1)
            keep &= (hi[:, 0] >= box[0]) & (lo[:, 0] <= box[2]) & (hi[:, 1] >= box[1]) & (lo[:, 1] <= box[3])
        cols = np.array([name_color(m) for m in sc.materials] or [(0, 0, 0)], float)
        tris = [sc.tris[keep].astype(np.float64)]
        colour = [cols[sc.mat[keep]]]
        owner = [sc.node[keep].astype(np.int64)]
        tool = [(sc.flags[keep] & FI.TOOL) > 0]
        plants = [np.zeros(int(keep.sum()), bool)]
        if props:
            pt, pc, po, pp = [], [], [], []
            for k, pr in enumerate(sc.props):
                if not pr.get('lo'): continue
                if box is not None and (pr['hi'][0] < box[0] or pr['lo'][0] > box[2] or pr['hi'][1] < box[1] or pr['lo'][1] > box[3]): continue
                plant = any(w in pr['model'].lower() for w in PLANT)
                rgb = (84, 120, 60) if plant else (176, 150, 112)
                for t in _box_tris(pr['lo'], pr['hi']):
                    pt.append(t); pc.append(rgb); po.append(-1 - k); pp.append(plant)
            if pt:
                tris.append(np.array(pt, float)); colour.append(np.array(pc, float)); owner.append(np.array(po, np.int64))
                tool.append(np.zeros(len(pt), bool)); plants.append(np.array(pp, bool))
        s.tris = np.concatenate(tris).reshape(-1, 3, 3); s.colour = np.concatenate(colour).reshape(-1, 3)
        s.owner = np.concatenate(owner); s.tool = np.concatenate(tool); s.plant = np.concatenate(plants)
        n = np.cross(s.tris[:, 1] - s.tris[:, 0], s.tris[:, 2] - s.tris[:, 0])
        ln = np.linalg.norm(n, axis=1, keepdims=True)
        s.normal = np.divide(n, ln, out=np.zeros_like(n), where=ln > 1e-9)


def _clip_near(cam):
    """cam (N, 3, 3) camera-space triangles (x right, y up, z depth); -> (M, 3, 3), index of the source triangle"""
    inside = cam[:, :, 2] >= NEAR
    cnt = inside.sum(axis=1)
    out, src = [cam[cnt == 3]], [np.where(cnt == 3)[0]]

    def cut(a, b):
        t = ((NEAR - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None]
        return a + (b - a) * t
    for want in (1, 2):
        idx = np.where(cnt == want)[0]
        if not len(idx): continue
        t = cam[idx]; ins = inside[idx]
        # rotate each triangle so vertex 0 is the odd one out (the lone inside vertex, or the lone outside one)
        odd = np.argmax(ins if want == 1 else ~ins, axis=1)
        r = np.stack([t[np.arange(len(t)), (odd + k) % 3] for k in range(3)], axis=1)
        a, b, c = r[:, 0], r[:, 1], r[:, 2]
        if want == 1:
            out.append(np.stack([a, cut(a, b), cut(a, c)], axis=1)); src.append(idx)
        else:
            ab, ac = cut(b, a), cut(c, a)
            out.append(np.stack([b, c, ac], axis=1)); src.append(idx)
            out.append(np.stack([b, ac, ab], axis=1)); src.append(idx)
    return np.concatenate(out), np.concatenate(src)


def _raster(screen, w, h, stipple=None):
    """z-buffer: screen (N, 3, 3) pixel x, y and depth; -> (depth (h*w), triangle index (h*w), -1 = none).
    stipple (N,) bool: those triangles cover one pixel in four (plants: what stands behind them shows through)"""
    depth = np.full(w * h, np.inf); index = np.full(w * h, -1, np.int64)
    if not len(screen): return depth, index
    lo = np.floor(screen[:, :, :2].min(axis=1)).astype(int); hi = np.ceil(screen[:, :, :2].max(axis=1)).astype(int)
    ok = (hi[:, 0] >= 0) & (lo[:, 0] < w) & (hi[:, 1] >= 0) & (lo[:, 1] < h)
    lo = np.clip(lo, 0, [w - 1, h - 1]); hi = np.clip(hi, 0, [w - 1, h - 1])
    span = np.maximum(hi - lo + 1, 1).max(axis=1)
    alive = np.where(ok)[0]
    for k in sorted(set(int(2 ** math.ceil(math.log2(max(int(s), 1)))) for s in span[alive])):
        sel = alive[(span[alive] <= k) & ((span[alive] > k // 2) if k > 1 else True)]
        for part in np.array_split(sel, max(1, len(sel) * k * k // 3_000_000 + 1)):
            if not len(part): continue
            t = screen[part]
            gx = lo[part, 0][:, None, None] + np.arange(k)[None, :, None]
            gy = lo[part, 1][:, None, None] + np.arange(k)[None, None, :]
            gx, gy = np.broadcast_arrays(gx, gy)
            px, py = gx + 0.5, gy + 0.5
            a, b, c = t[:, 0], t[:, 1], t[:, 2]
            d = ((b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]))[:, None, None]
            okd = np.abs(d) > 1e-9; d = np.where(okd, d, 1)
            l1 = ((b[:, 1] - c[:, 1])[:, None, None] * (px - c[:, 0][:, None, None]) + (c[:, 0] - b[:, 0])[:, None, None] * (py - c[:, 1][:, None, None])) / d
            l2 = ((c[:, 1] - a[:, 1])[:, None, None] * (px - c[:, 0][:, None, None]) + (a[:, 0] - c[:, 0])[:, None, None] * (py - c[:, 1][:, None, None])) / d
            l3 = 1 - l1 - l2
            inside = okd & (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4) & (gx < w) & (gy < h)
            if stipple is not None:
                inside &= ~(stipple[part][:, None, None] & (((gx % 2) + (gy % 2)) > 0))
            # the third coordinate is interpolated linearly in screen space: perspective views pass -1/depth, which is linear there
            z = l1 * a[:, 2][:, None, None] + l2 * b[:, 2][:, None, None] + l3 * c[:, 2][:, None, None]
            pix = (gy * w + gx)[inside]; zz = z[inside]
            tri = np.broadcast_to(part[:, None, None], inside.shape)[inside]
            if not len(pix): continue
            order = np.lexsort((zz, pix))
            pix, zz, tri = pix[order], zz[order], tri[order]
            first = np.ones(len(pix), bool); first[1:] = pix[1:] != pix[:-1]
            pix, zz, tri = pix[first], zz[first], tri[first]
            better = zz < depth[pix]
            depth[pix[better]] = zz[better]; index[pix[better]] = tri[better]
    return depth, index


def _shade(geo, src, depth, index, w, h, sky=True, view_dir=None):
    img = np.zeros((h * w, 3))
    hit = index >= 0
    t = src[index[hit]]
    n = geo.normal[t]
    if view_dir is not None:                         # light both sides: flip normals that face away from the eye
        n = np.where((n @ view_dir)[:, None] > 0, -n, n)
    lam = 0.45 + 0.55 * np.clip(n @ SUN, 0, 1)
    col = geo.colour[t] * lam[:, None]
    col = np.where(geo.tool[t][:, None], col * 0.5 + np.array((235, 110, 200)) * 0.5, col)
    img[hit] = col
    if sky:
        rows = np.repeat(np.linspace(0, 1, h), w)[~hit]
        img[~hit] = SKY_TOP * (1 - rows[:, None]) + SKY_LOW * rows[:, None]
    else:
        img[~hit] = (24, 24, 28)
    own = np.full(h * w, -10 ** 12, np.int64); own[hit] = geo.owner[t]
    o2 = own.reshape(h, w); d2 = np.where(np.isfinite(depth), depth, 1e12).reshape(h, w)
    edge = np.zeros((h, w), bool)
    edge[:, 1:] |= o2[:, 1:] != o2[:, :-1]; edge[1:, :] |= o2[1:, :] != o2[:-1, :]
    rel = np.abs(d2[:, 1:] - d2[:, :-1]) / np.maximum(np.minimum(d2[:, 1:], d2[:, :-1]), 1)
    edge[:, 1:] |= rel > 0.08
    rel = np.abs(d2[1:, :] - d2[:-1, :]) / np.maximum(np.minimum(d2[1:, :], d2[:-1, :]), 1)
    edge[1:, :] |= rel > 0.08
    img = img.reshape(h, w, 3)
    img[edge & hit.reshape(h, w)] *= 0.55
    return np.clip(img, 0, 255).astype(np.uint8)


def perspective(geo, eye, ang, w, h):
    fwd, right, up = _axes(ang)
    rel = geo.tris - np.asarray(eye, float)
    cam = np.stack([rel @ right, rel @ up, rel @ fwd], axis=-1)
    cam, src = _clip_near(cam)
    tan_h = math.tan(math.radians(45)) * (w / h) / (4 / 3)
    f = (w / 2) / tan_h
    screen = np.empty_like(cam)
    screen[..., 0] = w / 2 + cam[..., 0] / cam[..., 2] * f
    screen[..., 1] = h / 2 - cam[..., 1] / cam[..., 2] * f
    screen[..., 2] = -1.0 / cam[..., 2]
    inv, index = _raster(screen, w, h, geo.plant[src])
    depth = np.where(np.isfinite(inv), -1.0 / np.where(inv == 0, -1e-12, inv), np.inf)
    return _shade(geo, src, depth, index, w, h, True, fwd)


def top(geo, box, w, h):
    """orthographic view from above over box (x0, y0, x1, y1), north up; the picture keeps the box's aspect inside w x h"""
    x0, y0, x1, y1 = box
    scale = min(w / max(x1 - x0, 1), h / max(y1 - y0, 1))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    src = np.where(~geo.tool)[0]                    # tool faces (sky lids, clips over the map) would cover everything
    t = geo.tris[src]
    screen = np.empty_like(t)
    screen[..., 0] = w / 2 + (t[..., 0] - cx) * scale
    screen[..., 1] = h / 2 - (t[..., 1] - cy) * scale
    screen[..., 2] = 1e6 - t[..., 2]
    depth, index = _raster(screen, w, h, geo.plant[src])
    return _shade(geo, src, depth, index, w, h, False, np.array((0.0, 0.0, -1.0)))


def default_views(box, zlo, zhi):
    """four views from the corners of the box, looking at its centre from above the highest point"""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    size = max(x1 - x0, y1 - y0)
    out = []
    for ex, ey in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ez = max(zhi, zlo + 256) + size * 0.25
        dx, dy, dz = cx - ex, cy - ey, (zlo + zhi) / 2 - ez
        yaw = math.degrees(math.atan2(dy, dx)); pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        out.append({'eye': (ex, ey, ez), 'ang': (pitch, yaw)})
    return out


def render(sc, out, view=None, eye=None, ang=None, box=None, size=SIZE, props=True, tools=True):
    from PIL import Image, ImageDraw
    w, h = size
    geo = Geometry(sc, props, tools, box)
    if box:
        b = box
    else:                                           # frame what is drawn: tool shells (sky boxes) can be far bigger
        drawn = geo.tris[~geo.tool] if (~geo.tool).any() else geo.tris
        lo3, hi3 = drawn.reshape(-1, 3).min(axis=0), drawn.reshape(-1, 3).max(axis=0)
        b = (float(lo3[0]), float(lo3[1]), float(hi3[0]), float(hi3[1]))
    if view == 'top':
        Image.fromarray(top(geo, b, w, h)).save(out); return out
    if eye is not None:
        Image.fromarray(perspective(geo, eye, ang or (0, 0), w, h)).save(out); return out
    zs = geo.tris[~geo.tool][..., 2] if (~geo.tool).any() else np.zeros(1)
    zlo, zhi = float(np.percentile(zs, 2)), float(np.percentile(zs, 98))
    tiles = [('top', top(geo, b, w, h))]
    for k, v in enumerate(default_views(b, zlo, zhi)):
        tiles.append(('eye %d %d %d  ang %d %d' % (*v['eye'], *v['ang']), perspective(geo, v['eye'], v['ang'], w, h)))
    sheet = Image.new('RGB', (w * 2, h * 3), (16, 16, 16))
    draw = ImageDraw.Draw(sheet)
    for k, (label, img) in enumerate(tiles):
        x, y = (k % 2) * w, (k // 2) * h
        sheet.paste(Image.fromarray(img), (x, y))
        draw.text((x + 8, y + 6), label, fill=(255, 255, 255))
    sheet.save(out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='Offline preview of a .vmap (no compile, no CS2)')
    ap.add_argument('vmap'); ap.add_argument('out'); ap.add_argument('--view', choices=['top'])
    ap.add_argument('--eye'); ap.add_argument('--ang', default='0,0'); ap.add_argument('--box'); ap.add_argument('--size', default='960x540')
    ap.add_argument('--no-props', action='store_true'); ap.add_argument('--no-tools', action='store_true'); ap.add_argument('--no-cache', action='store_true')
    a = ap.parse_args(argv)
    try:
        sc = FI.load(a.vmap, cache=not a.no_cache)
        size = tuple(int(v) for v in a.size.lower().split('x'))
        box = tuple(float(v) for v in a.box.split(',')) if a.box else None
        eye = tuple(float(v) for v in a.eye.split(',')) if a.eye else None
        ang = tuple(float(v) for v in a.ang.split(','))
        render(sc, a.out, a.view, eye, ang, box, size, not a.no_props, not a.no_tools)
    except (OSError, ValueError) as ex:
        print('cannot preview %s: %s' % (a.vmap, ex), file=sys.stderr); return 2
    print(a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
