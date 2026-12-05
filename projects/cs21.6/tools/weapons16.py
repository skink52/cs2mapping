"""The 1.6 guns as textured GLB files for the weapon builder (tools/weapons/build_weapon.py), from the player's own 1.6 install.

Each v_<gun>.mdl (the first-person model: the most detailed 1.6 mesh) is read in its reference pose, the hands (view_glove /
view_skin / view_finger, newhand) are left out, and the gun goes to <out>/<gun>.glb (one material per 1.6 texture, the 8-bit
texture as a PNG inside, masked textures keep their see-through colour as alpha) with a report of its bones and size. The GoldSrc
axes are kept: +X forward (muzzle), +Y left, +Z up, 1 unit = 1 inch as in CS2.

The CS2 weapon each one replaces is CS2_CLASS below (the 1.6 -> CS2 roster of the map script, src/cs2/40_buy.js). Building a CS2
weapon model from a GLB needs the stock CS2 weapon decompiled to ModelDoc (skeleton + animations; trenchwarfare-cs2
docs/weapons_handover.md): STOCK_BASE names it; `--stock <dir>` lists which bases are there.

usage: python -I tools/weapons16.py <Half-Life/cstrike> <out dir> [--stock <dir with weapon_*.vmdl decompiles>] [--only ak47,m4a1]
  writes <out>/<gun>.glb, <out>/<gun>_tex/*.png, <out>/weapons16.json, <out>/sheet.png (a side view of every gun)
"""
import os, sys, json, struct
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from goldsrc.mdl import MDL   # noqa: E402

# 1.6 gun -> (CS2 weapon class it stands for in mg_cs16, stock model the builder rigs it to)
CS2_CLASS = {
    'ak47': ('weapon_ak47', 'weapon_rif_ak47'), 'm4a1': ('weapon_m4a1_silencer', 'weapon_rif_m4a1_silencer'),
    'aug': ('weapon_aug', 'weapon_rif_aug'), 'sg552': ('weapon_sg556', 'weapon_rif_sg556'),
    'famas': ('weapon_famas', 'weapon_rif_famas'), 'galil': ('weapon_galilar', 'weapon_rif_galilar'),
    'awp': ('weapon_awp', 'weapon_snip_awp'), 'scout': ('weapon_ssg08', 'weapon_snip_ssg08'),
    'g3sg1': ('weapon_g3sg1', 'weapon_snip_g3sg1'), 'sg550': ('weapon_scar20', 'weapon_snip_scar20'),
    'm249': ('weapon_m249', 'weapon_mach_m249'), 'm3': ('weapon_nova', 'weapon_shot_nova'),
    'xm1014': ('weapon_xm1014', 'weapon_shot_xm1014'), 'mp5': ('weapon_mp5sd', 'weapon_smg_mp5sd'),
    'tmp': ('weapon_mp9', 'weapon_smg_mp9'), 'mac10': ('weapon_mac10', 'weapon_smg_mac10'),
    'ump45': ('weapon_ump45', 'weapon_smg_ump45'), 'p90': ('weapon_p90', 'weapon_smg_p90'),
    'glock18': ('weapon_glock', 'weapon_pist_glock18'), 'usp': ('weapon_usp_silencer', 'weapon_pist_usp_silencer'),
    'p228': ('weapon_p250', 'weapon_pist_p250'), 'deagle': ('weapon_deagle', 'weapon_pist_deagle'),
    'fiveseven': ('weapon_fiveseven', 'weapon_pist_fiveseven'), 'elite': ('weapon_elite', 'weapon_pist_elite'),
    'knife': ('weapon_knife', 'weapon_knife_default_t'), 'hegrenade': ('weapon_hegrenade', 'weapon_hegrenade'),
    'flashbang': ('weapon_flashbang', 'weapon_flashbang'), 'smokegrenade': ('weapon_smokegrenade', 'weapon_smokegrenade'),
    'c4': ('weapon_c4', 'weapon_c4'),
}
HAND_TEX = ('view_glove', 'view_skin', 'view_finger', 'newhand')
HAND_PARTS = ('rhand', 'lhand', 'hands')


def gun_mesh(m):
    """positions, normals, uvs, triangles per texture index, and the bone of each position"""
    P, N, UV, B, prims = [], [], [], [], {}
    for bp in m.bodyparts:
        if bp['name'].lower() in HAND_PARTS: continue
        model = bp['models'][0]
        V, Nn = m.world(model)
        for mesh in model['meshes']:
            ti = m.skinref[mesh['skin']] if m.skinref else mesh['skin']
            t = m.textures[ti]
            if t['name'].lower().startswith(HAND_TEX): continue
            for tri in mesh['tris']:
                idx = []
                for (vi, ni, s, tt) in tri:
                    P.append(V[vi]); N.append(Nn[ni]); UV.append((s / t['w'], tt / t['h'])); B.append(int(model['vbone'][vi]))
                    idx.append(len(P) - 1)
                prims.setdefault(ti, []).append(idx[::-1])     # GoldSrc winds clockwise
    return np.array(P), np.array(N), np.array(UV), np.array(B), prims


def png_bytes(img):
    import io
    b = io.BytesIO(); img.save(b, 'PNG'); return b.getvalue()


def write_glb(path, P, N, UV, prims, tex_imgs):
    bin_ = bytearray(); views, accs, meshes, mats, imgs, texs = [], [], [], [], [], []

    def view(data, target=None):
        while len(bin_) % 4: bin_.append(0)
        views.append({'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(data), **({'target': target} if target else {})})
        bin_.extend(data); return len(views) - 1

    def acc(arr, typ, comp=5126, minmax=False):
        a = {'bufferView': view(arr.tobytes(), 34962 if comp == 5126 else 34963), 'componentType': comp,
             'count': int(arr.shape[0] if arr.ndim > 1 else arr.size), 'type': typ}
        if minmax: a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
        accs.append(a); return len(accs) - 1
    pa = acc(P.astype(np.float32), 'VEC3', minmax=True)
    na = acc((N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)).astype(np.float32), 'VEC3')
    ua = acc(UV.astype(np.float32), 'VEC2')
    out = []
    for ti, tris in prims.items():
        name, img = tex_imgs[ti]
        imgs.append({'bufferView': view(png_bytes(img)), 'mimeType': 'image/png', 'name': name})
        texs.append({'source': len(imgs) - 1})
        mat = {'name': name, 'pbrMetallicRoughness': {'baseColorTexture': {'index': len(texs) - 1}, 'metallicFactor': 0.0, 'roughnessFactor': 0.8}}
        if img.mode == 'RGBA' and img.getextrema()[3][0] < 255: mat['alphaMode'] = 'MASK'
        mats.append(mat)
        ia = acc(np.array(tris, np.uint32).reshape(-1), 'SCALAR', comp=5125)
        out.append({'attributes': {'POSITION': pa, 'NORMAL': na, 'TEXCOORD_0': ua}, 'indices': ia, 'material': len(mats) - 1})
    while len(bin_) % 4: bin_.append(0)
    g = {'asset': {'version': '2.0', 'generator': 'cs21.6 weapons16.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
         'nodes': [{'mesh': 0, 'name': os.path.splitext(os.path.basename(path))[0]}], 'meshes': [{'primitives': out}],
         'materials': mats, 'images': imgs, 'textures': texs, 'samplers': [], 'accessors': accs, 'bufferViews': views,
         'buffers': [{'byteLength': len(bin_)}]}
    js = json.dumps(g, separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(bin_), 0x004E4942)); f.write(bytes(bin_))


def side_view(P, UV, prims, tex_imgs, size=(360, 160)):
    """a flat side view (looking along +Y): textured triangles painted back to front, for the contact sheet"""
    W, H = size
    if not len(P): return Image.new('RGB', size, (40, 40, 40))
    lo, hi = P.min(0), P.max(0)
    s = 0.9 * min(W / max(hi[0] - lo[0], 1), H / max(hi[2] - lo[2], 1))
    img = Image.new('RGB', size, (30, 30, 36)); px = np.array(img)
    zbuf = np.full((H, W), -1e9)
    for ti, tris in prims.items():
        tex = np.array(tex_imgs[ti][1].convert('RGB')); th, tw = tex.shape[:2]
        for t in tris:
            q = P[t]; u = UV[t]
            x = (q[:, 0] - (lo[0] + hi[0]) / 2) * s + W / 2; y = H / 2 - (q[:, 2] - (lo[2] + hi[2]) / 2) * s
            x0, x1 = int(max(0, np.floor(x.min()))), int(min(W - 1, np.ceil(x.max()))); y0, y1 = int(max(0, np.floor(y.min()))), int(min(H - 1, np.ceil(y.max())))
            if x1 < x0 or y1 < y0: continue
            d = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
            if abs(d) < 1e-9: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            w1 = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / d
            w2 = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / d
            w0 = 1 - w1 - w2
            ins = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            depth = -(w0 * q[0, 1] + w1 * q[1, 1] + w2 * q[2, 1])      # nearer = smaller y (camera on -Y side)
            reg = zbuf[y0:y1 + 1, x0:x1 + 1]
            ok = ins & (depth > reg)
            if not ok.any(): continue
            uu = (w0 * u[0, 0] + w1 * u[1, 0] + w2 * u[2, 0]) % 1.0; vv = (w0 * u[0, 1] + w1 * u[1, 1] + w2 * u[2, 1]) % 1.0
            col = tex[(vv * (th - 1)).astype(int), (uu * (tw - 1)).astype(int)]
            reg[ok] = depth[ok]
            sub = px[y0:y1 + 1, x0:x1 + 1]; sub[ok] = col[ok]
    return Image.fromarray(px)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    opt = {argv[i]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
    for v in opt.values():
        if v in args: args.remove(v)
    cstrike, out = args[:2]
    only = set(opt['--only'].split(',')) if '--only' in opt else None
    stock = set()
    if '--stock' in opt and os.path.isdir(opt['--stock']):
        stock = {f[:-5] for f in os.listdir(opt['--stock']) if f.endswith('.vmdl')}
    os.makedirs(out, exist_ok=True)
    report, tiles = {}, []
    for gun, (cls, base) in CS2_CLASS.items():
        if only and gun not in only: continue
        src = os.path.join(cstrike, 'models', 'v_%s.mdl' % gun)
        if not os.path.exists(src): print('missing', src); continue
        m = MDL(src)
        posed = m.pose(0, 0)        # idle, first frame: the gun assembled as held
        P, N, UV, B, prims = gun_mesh(m)
        tex_imgs = {}
        tdir = os.path.join(out, gun + '_tex'); os.makedirs(tdir, exist_ok=True)
        for ti in prims:
            t = m.textures[ti]
            img = Image.fromarray(m.texture_rgba(ti), 'RGBA')
            if not (t['flags'] & 0x40): img = img.convert('RGB')
            name = os.path.splitext(t['name'])[0].lower()
            img.save(os.path.join(tdir, name + '.png'))
            tex_imgs[ti] = (name, img)
        write_glb(os.path.join(out, gun + '.glb'), P, N, UV, prims, tex_imgs)
        lo, hi = (P.min(0), P.max(0)) if len(P) else (np.zeros(3), np.zeros(3))
        bones = sorted({m.bones[b]['name'] for b in set(B.tolist())})
        report[gun] = {'source': 'cstrike/models/v_%s.mdl' % gun, 'cs2_class': cls, 'stock_base': base,
                       'stock_base_available': base in stock, 'triangles': int(sum(len(t) for t in prims.values())),
                       'textures': [tex_imgs[t][0] for t in prims], 'bones': bones,
                       'bounds': [np.round(lo, 2).tolist(), np.round(hi, 2).tolist()], 'length': round(float(hi[0] - lo[0]), 2)}
        tile = side_view(P, UV, prims, tex_imgs)
        from PIL import ImageDraw
        ImageDraw.Draw(tile).text((6, 4), '%s -> %s%s' % (gun, cls, '' if base in stock else '  (no stock base)'), fill=(255, 210, 120))
        tiles.append(tile)
        print('%-12s %5d tris  %5.1f long  %-22s base %s%s' % (gun, report[gun]['triangles'], report[gun]['length'], cls, base,
                                                              '' if base in stock else '  (not decompiled)'))
    json.dump(report, open(os.path.join(out, 'weapons16.json'), 'w'), indent=1)
    if tiles:
        cols = 4; rows = (len(tiles) + cols - 1) // cols; w, h = tiles[0].size
        sheet = Image.new('RGB', (cols * w, rows * h), (0, 0, 0))
        for i, t in enumerate(tiles): sheet.paste(t, ((i % cols) * w, (i // cols) * h))
        sheet.save(os.path.join(out, 'sheet.png'))
    print('%d guns -> %s; stock bases decompiled: %d of %d' % (len(report), out, sum(r['stock_base_available'] for r in report.values()), len(report)))


if __name__ == '__main__':
    main(sys.argv[1:])
