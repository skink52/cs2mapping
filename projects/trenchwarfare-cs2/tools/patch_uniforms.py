"""Adds a hidden cache prop_dynamic (tw_uniform_N, below the lobby) for every soldier player model in <addon>/models/tw/players so
the script can SetModel to it, straight onto the user's latest vmap (nothing else changes). Re-running only adds missing ones.
Usage: patch_uniforms.py <user vmap> <out vmap> <addon>                 inside stage 0b_gen: the four tw_ soldiers only
       patch_uniforms.py --in V --out V [--stage out/addon] [--targets T] [--report R]     chain stage 8u_uniforms (22 Dec 2026), guarded: one prop per model in NEW
The names are fixed (NEW, in this order: tw_uniform_5 ..): a model that is not in out/addon or the addon yet still gets its prop and is reported as MISSING; the gate (check_world
"models", check_contract) and the compile then stop on it. A build without the new soldiers: leave the stage out of deploy_tw.py's list. AI-generated (Claude) for skink52."""
import os, sys
NEW = ['bf1_uk_assault', 'bf1_uk_assault_2', 'bf1_uk_scout', 'bf1_uk_scout_2', 'bf1_uk_support', 'bf1_uk_gasmask', 'bf1_uk_medic', 'bf1_uk_pilot',
       'bf1gw_inf_1', 'bf1gw_inf_2', 'bf1gw_inf_3', 'bf1gw_inf_4', 'bf1gw_inf_5', 'bf1gw_inf_6', 'bf1gw_stoss', 'bf1gw_stoss_mask', 'bf1gw_pioneer', 'bf1gw_greatcoat', 'bf1gw_nco', 'bf1gw_officer']
# the 19 shop uniforms skink52 chose (26 Dec 2026), models/player/tw/<id>/<id>.vmdl; id = the id of the catalogue row. The first nine take the props of the nine looks nobody wears (they were
# never sold and the new ones replace them), the rest get tw_uniform_25 ..: chain stage 9y_shop (--shop)
SHOP = ['highlander', 'flyingace', 'britofficer', 'gashood', 'trenchraider', 'ragsniper', 'sikhsoldier', 'slouchhat', 'redcap', 'tankcrewman',
        'trenchknight', 'blackace', 'flamethrower', 'pickelhaube', 'visorhelmet', 'wintersentry', 'ironcap', 'staffofficer', 'stormtrooper']
FREE = ['bf1_uk_gasmask', 'bf1_uk_medic', 'bf1_uk_pilot', 'bf1gw_stoss', 'bf1gw_stoss_mask', 'bf1gw_pioneer', 'bf1gw_greatcoat', 'bf1gw_nco', 'bf1gw_officer']
KEYS = dict(solid='0', rendercolor='255 255 255', skin='default', DefaultAnim='', disableshadows='1', fademindist='-1', fademaxdist='0', StartDisabled='0', HoldAnimation='0', RandomAnimation='0')


def spot(n):
    """tw_uniform_n: rows of eight, 160 u apart, x -640..480 (the old row went on along x and would have left the pools' space), rows 160 u apart behind the first"""
    n -= 1; return (-640 + 160 * (n % 8), 640 - 160 * (n // 8), -3600)


def stage():
    import patch_seams as PS, look_lib as L
    a = L.args(__doc__, ('--stage', dict(default=os.path.join(L.OUT, 'addon')))); L.ROOTS[0] = os.path.abspath(a.stage); K = L.Patch(a, 'patch_uniforms', PS.V, PS.dmx, PS.safepath); m = K.m
    have = {m.name(e): m.P(e, 'model', '') for e in m.entities() if m.name(e).startswith('tw_uniform_')}; missing = []
    for i, n in enumerate(NEW, 5):
        nm, mo = 'tw_uniform_%d' % i, 'models/tw/players/%s/%s.vmdl' % (n, n)
        if nm in have:
            if have[nm] != mo: sys.exit('patch_uniforms: %s exists with %s, wanted %s: nothing written' % (nm, have[nm], mo))
            continue
        if not L.find(mo): missing.append(mo)
        d = dict(KEYS, targetname=nm); e = K.prop(mo, spot(i), (0, 0, 0), 'tw_gen', 'hidden precache prop of a soldier model', cls='prop_dynamic', **d)
        for k in ('bakelighting', 'lodlevel', 'baketoworld', 'rendertocubemaps'): m.delp(e, k)                # as the four old ones: a prop_dynamic has none of them
    K.rep.update(missing=missing); [print('MISSING model (build stopper): %s' % x) for x in missing]; K.save('%d uniform props, %d of their models missing' % (len(NEW), len(missing)))


def shop():
    import patch_seams as PS, look_lib as L
    a = L.args(__doc__, ('--stage', dict(default=os.path.join(L.OUT, 'addon'))), ('--shop', dict(action='store_true'))); L.ROOTS[0] = os.path.abspath(a.stage); K = L.Patch(a, 'patch_uniforms', PS.V, PS.dmx, PS.safepath); m = K.m
    props = {m.name(e): e for e in m.entities() if m.name(e).startswith('tw_uniform_')}; model = lambda s: 'models/player/tw/%s/%s.vmdl' % (s, s)
    if any(m.P(e, 'model', '').startswith('models/player/tw/') for e in props.values()): sys.exit('patch_uniforms --shop: the map holds shop uniforms already: nothing written')
    names = ['tw_uniform_%d' % (5 + NEW.index(n)) for n in FREE]; names += ['tw_uniform_%d' % (5 + len(NEW) + i) for i in range(len(SHOP) - len(names))]; rows = []; missing = [model(s) for s in SHOP if not L.find(model(s))]
    for s, nm in zip(SHOP, names):
        if nm in props: K.key(props[nm], 'model', model(s), 'shop uniform in place of a look nobody wears'); K.assets.add(model(s))
        else:
            e = K.prop(model(s), spot(int(nm[11:])), (0, 0, 0), 'tw_gen', 'hidden precache prop of a shop uniform', cls='prop_dynamic', **dict(KEYS, targetname=nm))
            for k in ('bakelighting', 'lodlevel', 'baketoworld', 'rendertocubemaps'): m.delp(e, k)
        rows.append((nm, s))
    K.rep.update(missing=missing, props=rows); [print('MISSING model (build stopper): %s' % x) for x in missing]; K.save('%d shop uniforms, %d of their models missing' % (len(rows), len(missing)))


if '--shop' in sys.argv: shop(); sys.exit(0)
if '--in' in sys.argv: stage(); sys.exit(0)
import dmx, vmaplib
from vmaplib import ent

SRC, OUTPATH, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
GROUP = 'tw_gen'
d = dmx.DMX.load(SRC); root = d.root; world = root.get('world')
vmaplib.init(d, OUT)
kids = [a for a in world.attrs if a[0] == 'children'][0]
have, used = set(), set()
for c in kids[2]:
    if c.type == 'CMapEntity':
        ep = c.get('entity_properties'); nm = ep.get('targetname') or ''
        if nm.startswith('tw_uniform_'): have.add(ep.get('model')); used.add(nm)
pdir = os.path.join(OUT, 'models/tw/players')
models = sorted('models/tw/players/%s/%s.vmdl' % (n, n) for n in os.listdir(pdir)
                if n.startswith('tw_') and os.path.isfile(os.path.join(pdir, n, n + '.vmdl')))      # the new ones: stage 8u_uniforms
added = []
k = 1
for m in models:
    if m in have: continue
    while 'tw_uniform_%d' % k in used: k += 1
    used.add('tw_uniform_%d' % k)
    ent('prop_dynamic', (-800 + 160 * k, 640, -3600), (0, 0, 0), group=GROUP, targetname='tw_uniform_%d' % k, model=m, solid='0',
        rendercolor='255 255 255', skin='default', DefaultAnim='', disableshadows='1', fademindist='-1', fademaxdist='0', StartDisabled='0',
        HoldAnimation='0', RandomAnimation='0')
    added.append(m)
kids[2] = kids[2] + vmaplib.new_children
counts = {}
for c in kids[2]:
    if c.type == 'CMapEntity':
        cls = c.get('entity_properties').get('classname'); counts[cls] = counts.get(cls, 0) + 1
pre = {a[0]: a for a in d.prefix[0]}
ar = pre['map_asset_references'][2]
for m in added:
    if m not in ar: ar.append(m)
names = sorted(counts)
if 'map_subasset_reference_types' in pre:
    pre['map_subasset_reference_types'][2] = ['entity'] * len(names)
    pre['map_subasset_reference_names'][2] = names
    pre['map_subasset_reference_counts'][2] = [counts[n] for n in names]
d.elements = [root]
d.save(OUTPATH)
print('uniform cache props added:', added or 'none')
