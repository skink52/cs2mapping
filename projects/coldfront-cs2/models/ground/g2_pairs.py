"""g2_pairs.py: which materials tools/gen/seams.py needs for its strips. Only .vmat files, no pictures of their own. The names of the surfaces are those of seams.py.

  PAIRS     (a, b): material s_<a>_<b> = layer a / layer b / trodden snow. g2_table.py makes them
  EXTRA     key -> row for g2_table.MAT of the strips that need another third layer: open ground (grass, ballast, ash) lies under clean snow (`snow`), streets under trodden snow (`trod`). Where one goes over into the other
            a strip carries both (s_grass_snow: x shows trodden snow, y clean snow), so that no line shows in a closed cover. g2_table.py must take them in: `MAT.update(EXTRA)` after its loop over PAIRS
  RIM       surface -> (material key of the surface itself, the layer it shows beside a strip (its layer A), its snow layer)
AI-generated for skink52. Rendered in software, not seen in CS2."""
PAIRS = (('asphalt', 'gravel'), ('gravel', 'grass'), ('gravel', 'ballast'), ('gravel', 'ash'), ('earth', 'grass'), ('ballast', 'earth'), ('ash', 'earth'))
EXTRA = {
    's_grass_snow': dict(L=('grass', 'trod', 'snow'), turn=(0, 19, 19), pair=True), 's_ballast_snow': dict(L=('ballast', 'trod', 'snow'), turn=(0, 19, 19), pair=True), 's_ash_snow': dict(L=('ash', 'trod', 'snow'), turn=(0, 19, 19), pair=True),
    's_ballast_grass': dict(L=('ballast', 'grass', 'snow'), pair=True), 's_ash_grass': dict(L=('ash', 'grass', 'snow'), pair=True), 's_ballast_ash': dict(L=('ballast', 'ash', 'snow'), pair=True),
}
RIM = {'sett': ('g_sett', 'sett', 'trod'), 'cobble': ('g_fan', 'cobble', 'trod'), 'yard': ('g_yard', 'earth', 'trod'), 'asphalt': ('g_asph', 'asphalt', 'trod'), 'slab': ('g_slab', 'slab', 'trod'), 'base': ('g_base', 'slab_worn', 'trod'),
    'gravel': ('g_gravel', 'gravel', 'trod'), 'ballast': ('g_ballast', 'ballast', 'snow'), 'ash': ('g_ash', 'ash', 'snow'), 'earth': ('g_mud', 'earth', 'trod'), 'mud': ('g_mud', 'earth', 'trod'), 'ice': ('g_ice', 'ice', 'snow'),
    'grass': ('g_field', 'grass', 'snow'), 'snow': ('g_field', 'grass', 'snow')}
