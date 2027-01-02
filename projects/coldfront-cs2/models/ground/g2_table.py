"""g2_table.py: the winter ground set of 1 January 2027: which layers there are, which three make a material, which materials join two surfaces. The builder, the .vmat writer, the viewer and seams.py read only this.

LAYER  name -> (module.function that paints it, units one picture covers, surface sound). All pictures 2048 x 2048, tiling. One function may paint several layers at once.
MAT    key -> layers A, B, C. The mesh's texture place counts pictures of UNIT; paint x shows B, y shows C (snow), z is wetness, as ground_look.py and winter_mats.py paint them.
AI-generated for skink52. Rendered in software, not seen in CS2."""
UNIT = 512                                              # units one repeat of the mesh's texture place covers, for every material (g_slab: 600)
GREY = .85                                              # the ground's vertex tint swings round this (ground_own.GREY): colours are written that much lighter
LAYER = {
    'sett': ('g2_setts.sett', 512, 'concrete'), 'sett_worn': ('g2_setts.sett', 512, 'concrete'),
    'cobble': ('g2_cobble.cobble', 512, 'concrete'), 'cobble_worn': ('g2_cobble.cobble', 512, 'concrete'), 'yard': ('g2_cobble.yard', 512, 'concrete'),
    'asphalt': ('g2_asphalt.asphalt', 512, 'concrete'), 'asphalt_old': ('g2_asphalt.asphalt', 512, 'concrete'),
    'slab': ('g2_slab.slab', 600, 'concrete'), 'slab_worn': ('g2_slab.slab', 600, 'concrete'),
    'gravel': ('g2_gravel.gravel', 512, 'gravel'), 'ballast': ('g2_gravel.ballast', 512, 'gravel'), 'ash': ('g2_gravel.ash', 512, 'gravel'),
    'earth': ('g2_mud.earth', 512, 'dirt'), 'mud': ('g2_mud.mud', 512, 'mud'),
    'grass': ('g2_grass.grass', 512, 'grass'), 'grass_long': ('g2_grass.grass', 512, 'grass'),
    'snow': ('g2_snow.snow', 512, 'snow'), 'trod': ('g2_snow.trod', 512, 'snow'), 'slush': ('g2_snow.slush', 512, 'snow'), 'ice': ('g2_snow.ice', 512, 'glass'),
    'edge': ('g2_edge.edge', 512, 'concrete'), 'edge_worn': ('g2_edge.edge', 512, 'concrete'),
}
# mean colour of each layer (before GREY). DESIGN section 12 where it has a row; winter ones from winter_mats.py
COLOUR = {'sett': '565149', 'sett_worn': '4C4A45', 'cobble': '5A554D', 'cobble_worn': '6A665F', 'yard': '565149', 'asphalt': '535353', 'asphalt_old': '5D5C59', 'slab': '8E8C86', 'slab_worn': '7C7A74', 'gravel': '67655F', 'ballast': '3A3735', 'ash': '33302E',
    'earth': '4D453A', 'mud': '3E372E', 'grass': '6C695F', 'grass_long': '605D53', 'snow': 'D5D5E2', 'trod': 'C2C2CA', 'slush': '858687', 'ice': '68747D', 'edge': '6E6A64', 'edge_worn': '6B6963'}
# replaces the key of the same name in ctx.MATS (ground_look / ground_own / winter_mats). turn: degrees of layers B, C (about UV 0). A layer keeps its real size whatever UNIT is
MAT = {
    'g_sett': dict(L=('sett', 'sett_worn', 'trod')), 'g_fan': dict(L=('cobble', 'cobble_worn', 'trod')), 'g_yard': dict(L=('earth', 'yard', 'trod'), soft=(.12, .12)),
    'g_asph': dict(L=('asphalt', 'asphalt_old', 'trod'), turn=(0, 11, 19)), 'g_slab': dict(L=('slab', 'gravel', 'trod'), unit=600), 'g_base': dict(L=('slab_worn', 'gravel', 'trod'), unit=600),
    'g_ballast': dict(L=('ballast', 'ash', 'snow'), turn=(0, 27, 19), soft=(.20, .22)), 'g_field': dict(L=('grass', 'grass_long', 'snow'), turn=(0, 31, 19)), 'g_dirt': dict(L=('grass', 'earth', 'snow')), 'g_mud': dict(L=('earth', 'mud', 'trod')),
    'g_lane': dict(L=('earth', 'grass', 'trod')), 'g_gravel': dict(L=('gravel', 'earth', 'trod'), soft=(.20, .22)), 'g_ash': dict(L=('ash', 'mud', 'snow'), soft=(.20, .20)), 'g_ice': dict(L=('ice', 'slush', 'snow'), soft=(.32, .22)),
    'g_edge': dict(L=('edge', 'edge_worn', 'trod'), turn=(0, 0, 0)),
}
SOFT2, INFL2, SOFT3, INFL3 = .20, 1.0, .12, 2.0         # blend softness and influence of the height below, layers B and C; one material may set soft=(b, c), infl=(b, c)
# Materials for the strips of seams.py: s_<a>_<b> = layer a / layer b / trodden snow. Filled by seams (PAIRS there); only .vmat files, no pictures of their own
try: from g2_pairs import PAIRS, EXTRA
except ImportError: PAIRS, EXTRA = (), {}
for a, b in PAIRS: MAT['s_%s_%s' % (a, b)] = dict(L=(a, b, 'trod'), pair=True)
MAT.update(EXTRA)


def turn(key, i): return MAT[key].get('turn', (0, 0, 19))[i]
def unit(key): return MAT[key].get('unit', UNIT)
def soft(key): return MAT[key].get('soft', (SOFT2, SOFT3))
def infl(key): return MAT[key].get('infl', (INFL2, INFL3))
def sound(key): return tuple('snow' if n in ('snow', 'trod', 'slush') else LAYER[n][2] for n in MAT[key]['L'])
