"""The blowtorch as a CS2 weapon in the slot of weapon_taser: mesh, flame mesh, small hull, materials, vmdl, particles, and ONE scripts/weapons.vdata with the four launchers and the torch.
usage: python build_torch.py [--out DIR] [--stock DIR] [--size 2048] [--no-maps]
--stock: the stock guns and scripts/weapons.vdata as Source 2 Viewer writes them. Valve's files: neither they nor what is made from them goes into git. After a CS2 update extract them again, run this again.
--out:   a content addon folder (D:/work/warfare3/repair/addon). In it compile_list.txt, beside it torch.json (numbers).
Checked offline, nothing here was compiled or seen in CS2. Needs numpy, scipy, Pillow. AI-generated (Claude) for skink52."""
import hashlib, json, os, re, shutil, sys
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cf_torch as TT          # puts models/aa on the path
import bake, core, modelio
import handheld as H
from handheld import Raw, child, dmxmodel, fbxmesh, flat, joints, kv_dump, kv_load, nodes

OUT = 'D:/work/warfare3/repair/addon'; CACHE = os.environ.get('CF_TORCH_CACHE', 'D:/work/warfare3/repair/torch_cache'); ANIMS = ('dropped', 'inventory_inspect', 'inventory_icon')
ME, REL, MREL = 'cf_torch_hand', 'models/cf/cf_torch', 'materials/models/cf/cf_torch'; BODY, FLAME = MREL + '/cf_torch_a.vmat', MREL + '/cf_torch_flame.vmat'
MUZ = (26.230, -2.850, -0.470)          # TIP in the view frame of the stock idle clip: the picture tool measures it (muz())
CHARM = (TT.BX, 0, -2.0); TAGS = (-1.0, 0, -0.10)          # where a player's own charm hangs: from the top of the bottle, 4.5 u of bottle below it. Counter and name tag: inside the valve body
VDATA = dict(m_szWorldModel='resource_name:"%s/%s.vmdl"' % (REL, ME), m_vecMuzzlePos0='[ %.3f, %.3f, %.3f ]' % MUZ, m_iMaxClip1='2', m_iDefaultClip1='1', m_nDamage='0', m_flRange='1.0', m_nTracerFrequency='0', m_nKillAward='0')
FLAME_VMAT = '''// mg_coldfront blowtorch flame (made in code, AI-generated). Additive: black shows nothing.
// clip 0 = lit, 1 = out, 2 = lit: the script sets the clip. Stock's Zeus display reads $ent_ammo the same way. Not seen in CS2
Layer0
{
	shader "csgo_unlitgeneric.vfx"
	F_BLEND_MODE 4
	F_RENDER_BACKFACES 1
	F_DISABLE_Z_PREPASS 1
	TextureColor "%s"
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	g_flModelTintAmount "1.000"
	DynamicParams
	{
		g_vColorTint "return min(1,abs($ent_ammo-1))*(.85+.15*sin(time()*47));"
	}
}
'''


def atlas(size=None):
    core.CACHE = CACHE + '/' + hashlib.md5(open(TT.__file__, 'rb').read()).hexdigest()[:10]; return core.atlas(TT.MODEL, 'a', size) if size else core.atlas(TT.MODEL, 'a')


def maps(out, a):
    d = '%s/%s' % (out, MREL); os.makedirs(d, exist_ok=True); b = a['maps']; tex = {}
    for k, v in (('color', b['color']), ('normal', b['normal'] * 0.5 + 0.5), ('rough', b['rough']), ('metal', b['metal']), ('ao', b['ao'])):
        im = Image.fromarray(modelio.to8(v)); im = im.resize((im.size[0] // 2,) * 2, Image.LANCZOS) if k == 'ao' else im; tex[k] = '%s/cf_torch_a_%s.png' % (MREL, k); im.save(out + '/' + tex[k], compress_level=5)
    modelio.write_vmat(out, BODY, tex, comment='mg_coldfront blowtorch (made in code, AI-generated)')
    p = MREL + '/cf_torch_flame.png'; Image.fromarray((TT.flame_picture() * 255 + 0.5).astype(np.uint8)).save(out + '/' + p); open(out + '/' + FLAME, 'w', newline='\n').write(FLAME_VMAT % p)


def small_hull(V, most=16):
    """one convex piece round the torch with at most 16 corners: the corners that reach farthest, one by one. A full-mesh hull crashed a server when dropped"""
    from scipy.spatial import ConvexHull
    d = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)], float); d /= np.linalg.norm(d, axis=1)[:, None]; C = V[ConvexHull(V).vertices]; S = [int(i) for i in np.unique((C @ np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float).T).argmax(0))]
    while len(S) < most:
        q = ConvexHull(C[S], qhull_options='QJ').equations; f = (C @ q[:, :3].T + q[:, 3]).max(1); i = int(f.argmax())
        if f[i] < 0.02: break
        S.append(i)
    P = C[S]; h = ConvexHull(P); P = P[h.vertices]; h = ConvexHull(P); T = h.simplices.copy(); fl = np.einsum('ij,ij->i', np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), P[T].mean(1) - P.mean(0)) < 0; T[fl] = T[fl][:, ::-1]; return P, T, float(h.volume)


def weapon(out, stock, m, uv):
    src = stock + '/weapons/models/taser/weapon_pist_taser'; d = '%s/%s' % (out, REL); os.makedirs(d, exist_ok=True); head, v = kv_load(open(src + '.vmdl', encoding='utf-8').read())
    root = child(child(v, 'Skeleton'), 'Bone'); B = flat(root); wo = [b for b, _ in B].index('weapon_offset'); at = B[wo][1]; num = lambda a: [Raw('%.6f' % x) for x in a]
    fv, fn, ft, ff = TT.flame_mesh()
    for n, V, N, T, F, mat in (('body', m.V, m.N, uv, m.F, BODY), ('flame', fv, fn, ft, ff, FLAME)): dmxmodel.write_model('%s/%s_%s.dmx' % (d, ME, n), dmxmodel.build_model(ME, [joints(root)], '%s_%s' % (ME, n), V + at, N, T, fbxmesh.tangents(V, N, T, F), F, np.full(len(V), wo), mat))
    surf = child(v, 'PhysicsHullFile')['surface_prop']; P, T, vol = small_hull(m.V); dmxmodel.write_model('%s/%s_hull.dmx' % (d, ME), dmxmodel.build_model(ME + '_hull', [], '', P + at, None, None, None, T, None, '$' + surf, hull=True))
    for a in ANIMS: shutil.copyfile('%s_%s.dmx' % (src, a), '%s/%s_%s.dmx' % (d, ME, a))
    for n, l in list(nodes(v, 'RenderMeshFile')): n['filename'] = '%s/%s_body.dmx' % (REL, ME); l.append(dict(n, name='torch_flame', filename='%s/%s_flame.dmx' % (REL, ME)))
    for n, _ in nodes(v, 'AnimFile'): n['source_filename'] = '%s/%s_%s.dmx' % (REL, ME, n['name'])
    for n, _ in nodes(v, 'Attachment'):
        if n['name'] == 'muzzle_flash': n['parent_bone'] = 'weapon_offset'; n['relative_origin'] = num(TT.TIP); n['relative_angles'] = num((-TT.BEND, 0, 0))          # Source angles: a negative pitch points up
        if n['name'] in H.HIDE: n['relative_origin'] = num(CHARM if n['name'].startswith('keychain') else TAGS)
    for cls in ('StickerMarkup', 'KeychainMarkup', 'StickerMarkupList', 'KeychainMarkupList'):
        for n, l in list(nodes(v, cls)): l.remove(n)
    for n, _ in nodes(v, 'GenericGameData'):
        if n.get('game_class') == 'weapon_metadata': n['game_keys'].pop('magazine_model', None)
    for n, _ in nodes(v, 'Hitbox'): n['hitbox_mins'], n['hitbox_maxs'] = num(m.V.min(0)), num(m.V.max(0))
    for n, _ in nodes(v, 'PhysicsHullFile'): n['filename'] = '%s/%s_hull.dmx' % (REL, ME)
    open('%s/%s.vmdl' % (d, ME), 'w', newline='\n', encoding='utf-8').write(kv_dump(head, v))
    return dict(weapon='weapon_taser', model='%s/%s.vmdl' % (REL, ME), materials=[BODY, FLAME], triangles=len(m.F), flame_triangles=len(ff), vertices=len(m.V), bounds=[np.round(m.V.min(0), 2).tolist(), np.round(m.V.max(0), 2).tolist()], muzzle_flash=dict(origin=TT.TIP.tolist(), angles=[-TT.BEND, 0, 0]),
                flame_end=np.round(TT.TIP + TT.DIR * TT.FLAME, 2).tolist(), hull=dict(points=len(P), volume=round(vol, 1), surface=surf), clip=dict(lit=0, out=1, lit_too=2))


def vdata(stock, out):
    """handheld.py writes the whole stock file with the four launchers; the block of the Zeus is changed in that text, key by key"""
    log = H.vdata(stock, out, list(H.GUNS)); p = out + '/scripts/weapons.vdata'; t = open(p, encoding='utf-8').read(); a = t.index('\n\tweapon_taser = '); b = t.index('\n\t}', a); blk = t[a:b]; L = log['weapon_taser'] = {}
    for k, x in VDATA.items():
        q = re.findall(r'\n\t\t%s = [^\n]*' % k, blk); assert len(q) == 1, (k, q); L[k] = [q[0].split(' = ', 1)[1], x]; blk = blk.replace(q[0], '\n\t\t%s = %s' % (k, x))
    open(p, 'w', newline='\n', encoding='utf-8').write(t[:a] + blk + t[b:]); return log


def main(a):
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d; out = opt('--out', OUT).replace('\\', '/').rstrip('/'); stock = opt('--stock', H.STOCK); size = int(opt('--size', TT.MODEL['tex']['a']))
    os.makedirs(out, exist_ok=True); m = core.lods(TT.MODEL['parts']['torch'])[0]; A = atlas(size); uv = bake.atlas_uv(m, A['rects'][:len(m.charts)], size); J = weapon(out, stock, m, uv); J['texels_per_unit'] = round(float(A['density']), 1)
    if '--no-maps' not in a: maps(out, A)
    log = vdata(stock, out); import torch_fx; fx = torch_fx.write(out); bad = torch_fx.check(out)
    open(out + '/compile_list.txt', 'w', newline='\n').write('\n'.join([BODY, FLAME, J['model']] + sorted(fx, key=lambda p: (p.endswith('work.vpcf'), p)) + ['scripts/weapons.vdata']) + '\n'); json.dump(dict(torch=J, vdata=log), open(os.path.dirname(out) + '/torch.json', 'w', newline='\n'), indent=1); print(json.dumps(J, indent=1)); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
