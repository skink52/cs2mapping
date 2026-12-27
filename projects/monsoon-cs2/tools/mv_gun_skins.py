"""the skins of our own guns, two camouflages and gold (docs/WEAPONS.md "Skins"): textures, materials and the material groups in the models.

usage: python mv_gun_skins.py [<addon content out>] [--src D:/work/monsoon_pt13/skins_src/skins] [--only m16a1,m60] [--check] [--size]      default ../out/addon

Source: branch cloud/weapon-skins of warfare-cloud (the AKM: cloud/ak-family; the M1911: the same paint tool run on the PC, D:/work/monsoon_pt14/colt), design/weapon_skins/skins/<key>/<key>_<jungle|gold|leaf>_{color,rough,metal}.png. Writes
<key>_<camo|gold|camo2>_*.png and <key>_<camo|gold|camo2>.vmat (the gun's own .vmat with these three pictures; normal and occlusion are the gun's) and the groups `camo` (skin 1),
`gold` (skin 2) and `camo2` (skin 3) into <key>.vmdl and <key>_mag.vmdl. The server plugin counts on that order and those names. Nothing is converted: gold is metal, camo is not
(mv_guns_in.py calls groups() too, so bringing a gun in again keeps them). A gun without pictures is left as it is.
Size: CS2 packs roughness and METAL into one texture (seen in the compiled files, 26 Dec 2026: with metal at 2048 it came out at 2048 although roughness had 1024). So both are half
the size of the colour. --size: what the compiled skins will weigh, from the first ones CS2 made. AI-generated (Claude)."""
import io, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = 'D:/work/monsoon_pt13/skins_src/skins'
GUNS = {'m16a1': 'm16a1', 'xm177e2': 'xm177e2', 'm14_auto': 'm14', 'm60': 'm60', 'type56': 'type56', 'akm': 'akm', 'rpd': 'rpd', 'mosin_pu': 'mosin_pu', 'm70': 'm70', 'm40': 'm40', 'vz54': 'vz54',
        'thompson': 'thompson', 'swedish_k': 'swedish_k', 'tt33': 'tt33', 'm1911': 'm1911'}
SKINS = (('camo', 'jungle'), ('gold', 'gold'), ('camo2', 'leaf'))      # name in the model, name in the source; the order is the skin number: 1, 2, 3
PICS = {'color': ('RGB', 1), 'rough': ('L', 2), 'metal': ('L', 2)}      # mode, how many times smaller than the source
MB = {('camo', 2048): 4.05, ('gold', 2048): 3.3, ('camo2', 2048): 4.05, ('camo', 1024): 1.13, ('gold', 1024): .89, ('camo2', 1024): 1.13}, {1024: .93, 512: .25}      # colour; roughness + metal


def is_skin(f, key): return any(f.startswith('%s_%s' % (key, s)) for s, _ in SKINS)


def groups(d, folder, key):
    """the .vmdl (bytes) with the material groups, whatever it had before"""
    d = re.sub(rb'\t{3}\{\n\t{4}_class = "MaterialGroupList"\n.*?\n\t{3}\},\n', b'', d, flags=re.S)
    m = 'materials/models/weapons/mv/%s/%s' % (folder, key); t = lambda n, s: '\t' * n + s + '\n'
    g = t(3, '{') + t(4, '_class = "MaterialGroupList"') + t(4, 'children = ') + t(4, '[') + t(5, '{') + t(6, '_class = "DefaultMaterialGroup"') + t(6, 'remaps = [  ]') + t(6, 'use_global_default = false') + t(6, 'global_default_material = ""') + t(5, '},')
    for s, _ in SKINS:
        g += t(5, '{') + t(6, '_class = "MaterialGroup"') + t(6, 'name = "%s"' % s) + t(6, 'remaps = ') + t(6, '[') + t(7, '{') + t(8, 'from = "%s.vmat"' % m) + t(8, 'to = "%s_%s.vmat"' % (m, s)) + t(7, '},') + t(6, ']') + t(5, '},')
    g = (g + t(4, ']') + t(3, '},')).encode(); at = b'\t\t\t{\n\t\t\t\t_class = "RenderMeshList"\n'
    if d.count(at) != 1: raise SystemExit('PROBLEM %s: no single RenderMeshList to put the groups before' % folder)
    return d.replace(at, g + at)


def main(argv):
    val = lambda n, z: argv[argv.index(n) + 1] if n in argv else z
    src, only, check = val('--src', SRC), val('--only', None), '--check' in argv or '--size' in argv; args = [a for a in argv if not a.startswith('--') and a not in (src, only)]
    out = os.path.abspath(args[0] if args else os.path.join(HERE, '..', 'out', 'addon')).replace('\\', '/'); bad = 0; from PIL import Image
    tot = 0; num = 0
    for folder, key in GUNS.items():
        if only and folder not in only.split(',') and key not in only.split(','): continue
        have = [os.path.isfile('%s/%s/%s_%s_%s.png' % (src, key, key, a, k)) for _, a in SKINS for k in PICS]
        if not all(have) or not os.path.isfile('%s/models/weapons/mv/%s/%s.vmdl' % (out, folder, key)): print('%-9s %s, left out' % (folder, 'no model yet' if all(have) else '%d of %d pictures' % (sum(have), len(have)))); continue
        md, td, m = '%s/models/weapons/mv/%s' % (out, folder), '%s/materials/models/weapons/mv/%s' % (out, folder), 'materials/models/weapons/mv/%s/%s' % (folder, key); want = {}; n = 0
        vmat = open('%s/%s.vmat' % (td, key), 'rb').read()
        for s, a in SKINS:
            v = vmat
            for k, (mode, small) in PICS.items():
                o, w = ('%s%s_%s.png"' % (m, x, k) for x in ('', '_' + s)); o, w = o.encode(), w.encode()
                if v.count(o) != 1: raise SystemExit('PROBLEM %s: the .vmat does not name %s once' % (folder, o))
                v = v.replace(o, w); im = Image.open('%s/%s/%s_%s_%s.png' % (src, key, key, a, k)).convert(mode)
                if k == 'color': tot += MB[0][s, im.width] + MB[1][im.width // 2]; num += 1
                if small > 1: im = im.resize((im.width // small, im.height // small), Image.BOX)
                b = io.BytesIO(); im.save(b, 'PNG', compress_level=6); want['%s/%s_%s_%s.png' % (td, key, s, k)] = b.getvalue()
            want['%s/%s_%s.vmat' % (td, key, s)] = v
        for f in (key, key + '_mag'):
            p = '%s/%s.vmdl' % (md, f); d = open(p, 'rb').read(); want[p] = groups(d, folder, key)
        for p, d in want.items():
            if os.path.isfile(p) and open(p, 'rb').read() == d: continue
            n += 1
            if not check: open(p, 'wb').write(d)
        bad += n if '--check' in argv else 0; print('%-9s %2d files, %5.1f MB, %d %s' % (folder, len(want), sum(map(len, want.values())) / 1e6, n, 'differ' if check else 'written'))
    print('all %d skins compiled: about %d MB' % (num, tot))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
