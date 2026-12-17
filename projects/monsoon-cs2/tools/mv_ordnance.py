"""mg_monsoon helicopter ordnance models (overhaul 4, heli track): the 2.75 in rocket and the air-to-air missile, each with a lit motor.

usage: mv_ordnance.py <addon content dir> [--only rocket,missile] [--preview out.png]

Writes models/mv/fx/mv_rocket/mv_rocket.{smd,vmdl} and models/mv/fx/mv_missile/mv_missile.{smd,vmdl}, materials under
materials/models/mv/fx/ (flat painted bodies, self-lit nozzle and flame: csgo_vertexlitgeneric + F_SELF_ILLUM from fx_models.emissive).
Both are prop_dynamic pool props (mv_rocket_1..12 / mv_missile on mv_rocket_13..16, tools/mv_entities.py) that the script flies nose-first:
nose = +x, the tail (nozzle exit) at x = -23 on both, so the parented trail particle (mv_rocket_fx_<n>, 26 u behind the origin) sits
just aft of the flame on either model.

Rocket: 46 u, olive body, dull red-brown warhead band, four thin wrap fins at the tail, a dark nozzle ring with a white-hot throat
and an 18 u orange flame cone. Missile: 64 u (nose at +41), pale grey body, dark seeker dome, four small canards near the nose,
four large cruciform wings at the tail, the same lit motor, longer flame (26 u). One SMD, several materials (one triangle block each).

The shared fx_models.py (create/libsync.json) stays untouched: its bomb shape is the old mv_rocket, made with one stock material.
"""
import os, sys, argparse
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo, modelio, fx_models

PREFIX = modelio.CONF.get('model_prefix') or 'mv'
REL_M = 'models/%s/fx' % PREFIX
REL_T = 'materials/models/%s/fx' % PREFIX
COMMENT = 'mg_monsoon ordnance material (AI-generated)'


def painted(out, name, rgb, rough=0.55):
    """a flat painted (not self-lit) material: colour from a 4x4 png"""
    d = os.path.join(out, REL_T); os.makedirs(d, exist_ok=True)
    Image.new('RGB', (4, 4), tuple(rgb)).save(os.path.join(d, name + '_color.png'))
    v = int(round(rough * 255)); Image.new('L', (4, 4), v).save(os.path.join(d, name + '_rough.png'))
    open(os.path.join(d, name + '.vmat'), 'w', newline='\n').write(f"""// {COMMENT}
Layer0
{{
	shader "csgo_vertexlitgeneric.vfx"
	TextureColor "{REL_T}/{name}_color.png"
	TextureNormal "materials/default/default_normal.tga"
	TextureRoughness "{REL_T}/{name}_rough.png"
}}
""")
    return f'{REL_T}/{name}.vmat'


def along_x(m):
    """a lathe made around +z -> around +x (z becomes x)"""
    m.V = np.stack([m.V[:, 2], m.V[:, 1], -m.V[:, 0]], 1); m.N = np.stack([m.N[:, 2], m.N[:, 1], -m.N[:, 0]], 1)
    return m


def fins(n, size, at, roll0=0.0):
    """n fins rbox(size) centred at `at` (x, 0, z-out), spaced round the x axis"""
    out = []
    for k in range(n):
        f = geo.rbox(*size, r=0.15, mat='m'); R = geo.rot('x', roll0 + 360.0 / n * k)
        f.V = (f.V + np.array(at)) @ R.T; f.N = f.N @ R.T
        out.append(f)
    return out


def write_multi(out, name, parts):
    """parts: [(mesh, material name, vmat path)] -> one SMD (a triangle block per material) + a vmdl remapping each"""
    d = os.path.join(out, REL_M, name); os.makedirs(d, exist_ok=True)
    lines = ["version 1", "nodes", '0 "root" -1', "end", "skeleton", "time 0", "0 0 0 0 0 0 0", "end", "triangles"]
    fmt = "0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f"
    remaps, tris = [], 0
    for mesh, mat, vmat in parts:
        for f in mesh.F:
            lines.append(mat + '.vmat'); tris += 1
            for i in f:
                x, y, z = mesh.V[i]; nx, ny, nz = mesh.N[i]
                lines.append(fmt % (y, -x, z, ny, -nx, nz, 0.5, 0.5))          # modelio.write_smd's axis convention
        if (mat + '.vmat', vmat) not in remaps: remaps.append((mat + '.vmat', vmat))
    lines.append("end")
    open(os.path.join(d, name + '.smd'), 'w', newline='\n').write("\n".join(lines) + "\n")
    open(os.path.join(d, name + '.vmdl'), 'w', newline='\n').write(
        modelio.vmdl_text(name, f'{REL_M}/{name}', [name], remaps, [], archetype='', entity='prop_dynamic', single_lod=True))
    return f'{REL_M}/{name}/{name}.vmdl', tris


def motor(tail_x, flame_len, r_noz):
    """nozzle ring (dark), white-hot throat disc, flame cone: three meshes, the cone pointing -x from tail_x"""
    ring = along_x(geo.lathe([(r_noz * 0.62, -1.6), (r_noz, -1.2), (r_noz, 0.0), (r_noz * 0.62, 0.0)], sides=14, mat='m'))
    ring.V[:, 0] += tail_x
    throat = along_x(geo.lathe([(0.01, -0.2), (r_noz * 0.64, -0.2), (r_noz * 0.64, 0.0), (0.01, 0.0)], sides=14, mat='m'))
    throat.V[:, 0] += tail_x - 0.6
    L = flame_len
    flame = along_x(geo.lathe([(0.01, -L), (r_noz * 0.35, -L * 0.7), (r_noz * 0.8, -L * 0.3), (r_noz * 0.95, -L * 0.08), (r_noz * 0.6, 0.0)], sides=12, mat='m'))
    flame.V[:, 0] += tail_x - 1.2
    return ring, throat, flame


def build(out, only=None):
    want = lambda k: only is None or k in only
    olive = painted(out, 'ord_olive', (78, 84, 52)); band = painted(out, 'ord_band', (112, 52, 36))
    dark = painted(out, 'ord_dark', (28, 28, 26), 0.4); pale = painted(out, 'ord_pale', (196, 198, 190), 0.45)
    hot = fx_models.emissive(out, REL_T, 'ord_hot', (255, 244, 214), 60.0, COMMENT)
    flame = fx_models.emissive(out, REL_T, 'ord_flame', (255, 150, 52), 40.0, COMMENT)
    made = {}
    if want('rocket'):          # 46 u, nose at +23, tail at -23 (the old mv_rocket's length)
        body = along_x(geo.lathe([(0.01, -23.0), (2.3, -23.0), (2.4, -21.0), (2.4, 8.0), (2.5, 8.6), (2.5, 13.0)], sides=16, mat='m'))
        head = along_x(geo.lathe([(2.5, 13.0), (2.4, 16.0), (1.6, 20.0), (0.6, 22.4), (0.01, 23.0)], sides=16, mat='m'))
        fn = fins(4, (7.0, 0.35, 3.4), (-19.5, 0.0, 4.0), 45.0)
        ring, throat, fl = motor(-23.0, 18.0, 1.9)
        made['rocket'] = write_multi(out, 'mv_rocket', [(fx_models.merge([body] + fn), 'ord_olive', olive), (head, 'ord_band', band),
                                                       (ring, 'ord_dark', dark), (throat, 'ord_hot', hot), (fl, 'ord_flame', flame)])
    if want('missile'):         # 64 u, nose at +41, tail at -23
        body = along_x(geo.lathe([(0.01, -23.0), (2.7, -23.0), (2.9, -21.0), (2.9, 33.0), (2.6, 36.0)], sides=18, mat='m'))
        dome = along_x(geo.lathe([(2.6, 36.0), (2.2, 38.6), (1.3, 40.3), (0.01, 41.0)], sides=18, mat='m'))
        wings = fins(4, (11.0, 0.4, 5.6), (-16.0, 0.0, 5.6), 45.0)      # cruciform, X-mounted
        canards = fins(4, (4.0, 0.3, 2.4), (27.0, 0.0, 3.8), 45.0)
        ring, throat, fl = motor(-23.0, 26.0, 2.2)
        made['missile'] = write_multi(out, 'mv_missile', [(fx_models.merge([body] + wings + canards), 'ord_pale', pale), (dome, 'ord_dark', dark),
                                                         (ring, 'ord_dark', dark), (throat, 'ord_hot', hot), (fl, 'ord_flame', flame)])
    for k, (v, t) in made.items(): print('%-8s %s  (%d triangles)' % (k, v, t))
    return made


def preview(out, path):
    """GPU contact sheet (create/playermodels/cs2view.GPU, moderngl): both models, side and three-quarter views"""
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, '..', '..', '..', 'create', 'playermodels'))
    import cs2view
    g = cs2view.GPU()
    cols = {'ord_olive': (78, 84, 52), 'ord_band': (112, 52, 36), 'ord_dark': (28, 28, 26), 'ord_pale': (196, 198, 190),
            'ord_hot': (255, 250, 230), 'ord_flame': (255, 160, 60)}
    tiles = []
    for name in ('mv_rocket', 'mv_missile'):
        smd = os.path.join(out, REL_M, name, name + '.smd')
        if not os.path.exists(smd): continue
        rows = open(smd).read().split('triangles\n', 1)[1].splitlines()
        byMat = {}; V = []; N = []
        k = 0
        while k + 3 < len(rows) and rows[k] != 'end':
            mat = rows[k].replace('.vmat', ''); idx = []
            for r in rows[k + 1:k + 4]:
                a = [float(x) for x in r.split()[1:7]]
                V.append((-a[1], a[0], a[2])); N.append((-a[4], a[3], a[5])); idx.append(len(V) - 1)     # back from (y, -x, z)
            byMat.setdefault(mat, []).append(idx); k += 4
        V = np.array(V, 'f4'); N = np.array(N, 'f4'); UV = np.full((len(V), 2), 0.5, 'f4')
        fs = []
        for mat, faces in byMat.items():
            tex = np.zeros((4, 4, 3), np.uint8); tex[:] = cols.get(mat, (200, 0, 200))
            fs.append((faces, (tex, None, True)))
        for yaw in (90.0, 135.0, 200.0):
            tiles.append(g.draw([(V, N, UV, fs)], yaw, (V[:, 0].mean(), V[:, 1].mean(), V[:, 2].mean()), 3.2, (300, 180)))
    if not tiles: return None
    sheet = Image.new('RGB', (900, 180 * ((len(tiles) + 2) // 3)), (46, 50, 58))
    for i, t in enumerate(tiles): sheet.paste(t, ((i % 3) * 300, (i // 3) * 180))
    sheet.save(path); print('preview', path)
    return path


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='mg_monsoon rocket and missile models')
    ap.add_argument('out'); ap.add_argument('--only'); ap.add_argument('--preview')
    a = ap.parse_args()
    build(a.out, set(a.only.split(',')) if a.only else None)
    if a.preview: preview(a.out, a.preview)
