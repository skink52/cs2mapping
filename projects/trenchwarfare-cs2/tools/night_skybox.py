"""The 3D skybox's light at night like the main map's (2 Dec 2026, skink52: darker, to match the night sky). The skybox map is lit by its own
light_environment; this sets the same moonlight make_map.py gives tw_sun. Reads the addon's skybox map, writes out/step21/addon/maps/.
Compiled with the main map: build_maps.ps1 "final mg_trenchwarfare mg_trenchwarfare_3dskybox". AI-generated (Claude) for skink52.
usage: python tools/night_skybox.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
sys.path[:] = [os.path.join(PROJ, '..', '..', 'tools')] + sys.path
import vmapedit as V      # noqa: E402
SRC = r'C:\source1\links\content_addons\mg_trenchwarfare\maps\mg_trenchwarfare_3dskybox.vmap'
OUT = os.path.join(PROJ, 'out', 'step21', 'addon', 'maps', 'mg_trenchwarfare_3dskybox.vmap')
NIGHT = dict(color='160 176 205', brightness='0.75', skycolor='112 124 150', skyintensity='0.65')
m = V.Map(SRC)
L = [e for e in m.entities() if m.cls(e) == 'light_environment']
if len(L) != 1: sys.exit('want one light_environment in the skybox map, found %d' % len(L))
was = {k: m.P(L[0], k, '') for k in NIGHT}
for k, v in NIGHT.items(): m.setp(L[0], k, v)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
print('skybox light_environment %s -> %s; %d bytes' % (was, NIGHT, m.save(OUT)))
