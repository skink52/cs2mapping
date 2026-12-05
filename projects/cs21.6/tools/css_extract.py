"""The Counter-Strike: Source models tools/items_build.py uses, with their VMT / VTF materials, out of CS:S's cstrike_pak_dir.vpk.
CS:S's free dedicated server has them (Steam app 232330: steamcmd +login anonymous +app_update 232330 +quit, ~2.4 GB).

usage: python -I tools/css_extract.py <CS:S dir>/cstrike/cstrike_pak_dir.vpk <out dir>     (writes <out>/models/weapons/..., <out>/materials/...)
"""
import os, sys, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'create', 'playermodels')); sys.path.insert(0, HERE)
import vpk
from srcmdl import SrcModel
from vtf import _kv
PAK, OUT = sys.argv[1], sys.argv[2]
d = vpk.read_dir(PAK)[0]
def get(name):
    name = name.lower().replace(chr(92), '/')
    if name not in d: return False
    p = os.path.join(OUT, name); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'wb').write(vpk.extract(PAK, name)); return True
models = ['v_pist_elite', 'w_pist_elite', 'w_pist_elite_single', 'v_eq_fraggrenade', 'v_eq_flashbang', 'v_eq_smokegrenade', 'v_c4', 'w_c4',
          'w_eq_fraggrenade', 'w_eq_flashbang', 'w_eq_smokegrenade', 'v_knife_t', 'w_knife_t', 'w_knife_ct', 'w_c4_planted']
for m in models:
    for ext in ('.mdl', '.vvd', '.dx90.vtx', '.phy'): get('models/weapons/%s%s' % (m, ext))
    sm = SrcModel(os.path.join(OUT, 'models/weapons/%s.mdl' % m))
    for t in sm.textures:
        for cd in sm.cdtextures:
            vmt = 'materials/%s%s.vmt' % (cd.strip('/') + '/' if cd.strip('/') else '', t)
            if get(vmt):
                kv = open(os.path.join(OUT, vmt.lower()), encoding='latin-1').read()
                for k, v in re.findall(r'"?(\$\w+)"?\s+"?([^"\s]+)"?', kv):
                    if k.lower() in ('$basetexture', '$bumpmap', '$normalmap', '$phongexponenttexture', '$envmapmask', '$detail', '$selfillummask'):
                        get('materials/%s.vtf' % v.replace(chr(92), '/'))
                print(m, vmt); break
        else: print(m, 'MISSING material', t, sm.cdtextures)
