"""table.py: which layers make which material. build.py writes the .vmat files and materials.json from it, scene.py renders from the same numbers. AI-generated (Claude) for skink52.

LAYER: name -> (module.function that paints it, units one picture covers, surface sound)
MAT:   key  -> layers A, B, C (names), what the paint x / y / z means, wetness, scale and turn of layers B and C"""
WET = dict(strength=.90, rough=.12, dark=.45, puddle=.30)               # how our renders read vertex paint z; the .vmat numbers stand in vmats.py
LAYER = {
    'fan': ('setts.fan', 256, 'concrete'), 'fan_salt': ('setts.fan', 256, 'concrete'), 'gutter': ('setts.gutter', 128, 'concrete'), 'kerb': ('setts.kerb', 128, 'concrete'), 'stone': ('setts.stone', 128, 'concrete'),
    'sett': ('setts.sett', 256, 'concrete'), 'sett_worn': ('setts.sett', 256, 'concrete'), 'sett_small': ('setts.sett_small', 128, 'concrete'),
    'slab': ('roads.slab', 300, 'concrete'), 'slab_broken': ('roads.slab', 300, 'concrete'), 'asphalt': ('roads.asphalt', 256, 'asphalt'), 'asphalt_old': ('roads.asphalt', 256, 'asphalt'),
    'silt': ('soils.silt', 128, 'dirt'), 'earth': ('soils.earth', 128, 'dirt'), 'mud': ('soils.mud', 128, 'mud'), 'meadow': ('soils.meadow', 256, 'grass'), 'meadow_long': ('soils.meadow', 256, 'grass'),
    'plough': ('soils.plough', 256, 'dirt'), 'stubble': ('soils.stubble', 128, 'dirt'), 'gravel': ('soils.gravel', 128, 'gravel'), 'ballast': ('soils.ballast', 128, 'gravel'), 'ballast_oil': ('soils.ballast', 128, 'gravel'), 'cinders': ('soils.cinders', 128, 'gravel'),
    'salt': ('soils.salt', 128, 'gravel'), 'riverbed': ('soils.riverbed', 128, 'gravel'), 'yard': ('setts.yard', 256, 'concrete'),
}
MAT = {
    'cf_g_fan': dict(layers=('fan', 'fan_salt', 'silt'), x='salt white in the joints', y='silt and wet leaves, joints first', role='g_fan'),
    'cf_g_sett': dict(layers=('sett', 'sett_worn', 'silt'), x='worn by tracks and tyres', y='mud and silt, joints first', role='g_sett'),
    'cf_g_alley': dict(layers=('sett_small', None, 'silt'), x='-', y='silt', role='g_alley'),
    'cf_g_asphalt': dict(layers=('asphalt', 'asphalt_old', 'silt'), x='old: cracked, polished, stones out', y='mud and silt', role='g_asph'),
    'cf_g_slab': dict(layers=('slab', 'slab_broken', 'silt'), x='broken corners, cracks, tar repairs', y='mud and silt', role='g_slab'),
    'cf_g_slab_e': dict(layers=('slab', 'slab_broken', 'salt'), x='broken corners, cracks, tar repairs', y='salt dust', role='g_slab at flag E', bright={2: 1.2}),
    'cf_g_base': dict(layers=('slab', 'gravel', 'silt'), x='gravel', y='mud and silt', role='g_base'),
    'cf_g_sett_patch': dict(layers=('sett', 'asphalt', 'silt'), x='asphalt patches laid over the sett', y='mud and silt', role='east gate street', soft={1: .06}, bright={1: .75}),
    'cf_g_yard': dict(layers=('meadow', 'yard', 'mud'), x='farm yard cobble (0 = grass over the stones)', y='mud', role='g_yard', surface='concrete', xf={2: (1.0, 31.0)}),
    'cf_g_field': dict(layers=('meadow', 'meadow_long', 'earth'), x='long, lodged grass', y='bare earth', role='g_field', wr=dict(strength=.20, film=.7, puddle=0), wet=dict(g_fWetnessStrength='0.20', g_fPuddleRoughness='0.70', g_fPuddleStrength='0.0'), xf={1: (.83, 37.0), 2: (1.0, 19.0)}),
    'cf_g_dirt': dict(layers=('meadow', 'earth', 'mud'), x='earth', y='mud', role='g_dirt', surface='dirt', wr=dict(strength=.55, film=.35), wet=dict(g_fWetnessStrength='0.55', g_fPuddleRoughness='0.25'), xf={1: (1.0, 19.0), 2: (.71, 53.0)}),
    'cf_g_mud': dict(layers=('earth', 'mud', 'gravel'), x='mud', y='gravel and broken brick', role='g_mud', surface='mud', xf={0: (1.0, 19.0), 1: (.71, 53.0)}),
    'cf_g_plough': dict(layers=('stubble', 'plough', 'meadow'), x='ploughed', y='grass', role='g_plough', wr=dict(strength=.6, film=.35, puddle=0), wet=dict(g_fWetnessStrength='0.60', g_fPuddleRoughness='0.35', g_fPuddleStrength='0.0')),
    'cf_g_ballast': dict(layers=('ballast', 'ballast_oil', 'cinders'), x='oil and ash between the stones', y='rolled cinders', role='g_ballast *', wr=dict(strength=.6, film=.4, puddle=0), wet=dict(g_fWetnessStrength='0.60', g_fPuddleRoughness='0.40', g_fPuddleStrength='0.0'), xf={2: (1.0, 28.0)}),
    'cf_g_gravel': dict(layers=('gravel', 'earth', 'meadow'), x='earth', y='grass', role='ford track, verges of the slab road', soft={2: .10}, xf={1: (.83, 41.0)}),
    'cf_g_salt': dict(layers=('earth', 'salt', 'gravel'), x='salt crust', y='gravel', role='g_salt', xf={0: (1.0, 19.0), 1: (.77, 33.0)}),
    'cf_g_bed': dict(layers=('riverbed', 'silt', 'gravel'), x='silt in still water', y='gravel', role='river bed', wet=dict(g_fWetnessStrength='1.0')),
    'cf_g_gutter': dict(layers=('gutter', None, 'silt'), x='-', y='silt', role='g_gutter'),
    'cf_g_kerb': dict(layers=('kerb', None, None), x='-', y='-', role='edges.kerb only: four kerbs in one picture'),
    'cf_g_stone': dict(layers=('stone', None, 'silt'), x='-', y='silt', role='g_kerb'),
}


def soft(M, i): return M.get('soft', {}).get(i, .10 if i == 2 and M['layers'][2] == 'silt' else .22)                 # how wide layer i fades: silt has a crisp edge round the stones
def bright(M, i): return M.get('bright', {}).get(i, 1.0)                                                            # g_fTextureColorBrightness of layer i
def surface(M): return M.get('surface', LAYER[M['layers'][0]][2])
from decals import DECAL      # overlays: name -> what, size, tiles
