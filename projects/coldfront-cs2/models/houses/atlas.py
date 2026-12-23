"""Where everything sits in the two 4096 atlases. Strips run the full width and tile in U; cells do not tile. No pixels here: see tex.py.

strip: (atlas, y0, height px, px per unit along U, px per unit along V). cell: (atlas, x0, y0, w px, h px).
AI-generated (Claude) for skink52.
"""
N = 4096
PAD = 8            # px at a strip's top and bottom that repeat its edge, against mip bleeding

STRIPS = {
    # atlas A: walls
    'plaster':   ('a', 0, 1024, 7.0, 7.0),        # upper storeys, smooth lime render
    'plaster_g': ('a', 1024, 1024, 7.0, 7.0),     # ground storey: splash dirt low, fallen patches, repairs
    'rough':     ('a', 2048, 768, 5.2, 5.2),      # 1960s roughcast / East-side grey, 145 u high
    'brick':     ('a', 2816, 768, 5.2, 5.2),      # 145 u high
    'rubble':    ('a', 3584, 512, 5.2, 5.2),      # brick, stone, plaster and splinters: heaps, broken wall tops; 95 u, mirrored in V
    # atlas B: roof, timber, trims
    'tile':      ('b', 0, 1024, 6.0, 6.0),        # clay pantiles, 12 courses of 14 u = 168 u
    'slate':     ('b', 1024, 400, 7.0, 7.0),      # slate: roof, cheeks, slate-hung walls; 54 u
    'carved':    ('b', 1424, 112, 10.0, 10.0),    # sill beam with rope moulding and boat-shaped hollows (Schiffskehlen), oak, dark
    'timber':    ('b', 1536, 112, 10.0, 10.0),    # oak, dark; 9.6 u wide
    'timber2':   ('b', 1648, 112, 10.0, 10.0),    # oak, more weathered
    'timber_r':  ('b', 1760, 112, 10.0, 10.0),    # ox-blood red
    'boards':    ('b', 1872, 128, 8.0, 8.0),      # grey weathered boards, running along U, 14 u
    'base':      ('b', 2000, 152, 8.0, 8.0),      # sandstone plinth, 17 u high, dirty foot
    'zinc':      ('b', 2152, 64, 8.0, 8.0),
    'white':     ('b', 2216, 64, 10.0, 10.0),     # painted window wood
    'white2':    ('b', 2280, 48, 8.0, 7.0),       # the same in old ivory, East
    'paint_g':   ('b', 2328, 64, 10.0, 10.0),     # painted wood: takes the house's paint colour
    'stone':     ('b', 2392, 120, 8.0, 7.0),      # sills, steps, copings, 14.8 u
    'brick_c':   ('b', 2512, 128, 8.0, 6.0),      # chimney brick with soot, 18.7 u
    'ridge':     ('b', 2640, 60, 6.0, 5.0),       # plain clay: ridge and verge tiles, 8.8 u
}
CELLS = {
    'win0': ('b', 0, 2704, 464, 648), 'win1': ('b', 472, 2704, 464, 648), 'win2': ('b', 944, 2704, 464, 648), 'win3': ('b', 1416, 2704, 464, 648),
    'winlit': ('b', 1888, 2704, 464, 648), 'winbroken': ('b', 2360, 2704, 464, 648), 'winboard': ('b', 2832, 2704, 464, 648),
    'shutter': ('b', 3304, 2704, 256, 648), 'win60': ('b', 3568, 2704, 520, 648),
    'door0': ('b', 0, 3360, 432, 736), 'door1': ('b', 440, 3360, 432, 736),
    'shop0': ('b', 880, 3360, 912, 600), 'shop1': ('b', 1800, 3360, 912, 600),
    'sign0': ('b', 880, 3968, 528, 128), 'sign1': ('b', 1416, 3968, 528, 128), 'sign2': ('b', 1952, 3968, 528, 128), 'sign3': ('b', 2488, 3968, 528, 128), 'sign4': ('b', 3024, 3968, 528, 128), 'sign5': ('b', 3560, 3968, 528, 128),
    'stove': ('b', 2720, 3360, 256, 256), 'paper': ('b', 2984, 3360, 256, 256), 'fabric': ('b', 3248, 3360, 256, 256), 'floor': ('b', 3512, 3360, 256, 256),
    'beam_end': ('b', 3776, 3360, 128, 128), 'peg': ('b', 3912, 3360, 64, 64), 'dark': ('b', 3984, 3360, 104, 128), 'char': ('b', 3776, 3496, 312, 120),
    'soot': ('b', 2720, 3624, 336, 336), 'garage': ('b', 3064, 3624, 520, 336), 
    'good0': ('b', 3844, 3760, 60, 96), 'good1': ('b', 3908, 3760, 60, 96), 'good2': ('b', 3972, 3760, 60, 96), 'good3': ('b', 4036, 3760, 60, 96), 'good4': ('b', 3844, 3860, 60, 96), 'good5': ('b', 3908, 3860, 60, 96), 'good6': ('b', 3972, 3860, 60, 96), 'good7': ('b', 4036, 3860, 60, 96),
    'picture': ('b', 3976, 3624, 112, 128), 'poster': ('b', 3592, 3624, 240, 336), 'lamp': ('b', 3840, 3624, 128, 128),
}


def strip_h(name):
    a, y, h, pu, pv = STRIPS[name]
    return (h - 2 * PAD) / pv


# what the colour of one house's trim model may change; everything else in the trim keeps its own colour
PAINTED = {'paint_g', 'shutter', 'garage'} | {'sign%d' % i for i in range(6)}


def suv(name, u, v, u0=0.0, vscale=1.0):
    """u along the strip and v up from its foot, in units -> atlas (u, v_image)"""
    a, y, h, pu, pv = STRIPS[name]; v = min(max(v * vscale, 0.0), (h - 2 * PAD) / pv) / vscale
    return ((u + u0) * pu / N, (y + h - PAD - v * vscale * pv) / N)


def cuv(name, fu, fv, inset=1.5):
    """fractions 0..1 across and up a cell"""
    a, x, y, w, h = CELLS[name]
    return ((x + inset + fu * (w - 2 * inset)) / N, (y + h - inset - fv * (h - 2 * inset)) / N)


def atlas_of(name):
    return STRIPS[name][0] if name in STRIPS else CELLS[name][0]


# what a bullet or a boot meets, per strip or cell; names as in CS2's surfaceproperties (check them on the PC)
SURFACE = {'plaster': 'plaster', 'plaster_g': 'plaster', 'rough': 'concrete', 'brick': 'brick', 'rubble': 'gravel', 'tile': 'tile', 'slate': 'tile', 'stone': 'rock', 'base': 'rock', 'brick_c': 'brick', 'zinc': 'metal', 'ridge': 'tile', 'soot': 'plaster', 'paper': 'plaster', 'stove': 'tile', 'fabric': 'carpet', 'picture': 'wood'}
_IDX = None


def surface_at(at, uv):
    """the surface of a face, from where its texture lies"""
    global _IDX
    if _IDX is None: _IDX = [(k, a, 0, y, N, h) for k, (a, y, h, _, _) in STRIPS.items()] + [(k, a, x, y, w, h) for k, (a, x, y, w, h) in CELLS.items()]
    u, v = uv.mean(0) * N
    for k, a, x, y, w, h in _IDX:
        if a == at and y <= v <= y + h and (w == N or x <= u <= x + w): return ('glass' if k[:3] == 'win' and k != 'winboard' or k in ('shop0', 'shop1', 'dark') else SURFACE.get(k, 'wood')), k
    return 'default', None
