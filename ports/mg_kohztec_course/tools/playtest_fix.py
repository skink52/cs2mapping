"""mg_kohztec_course: after skink52's playtest of the 30 Nov build (AI-generated). Needs a full compile (world mesh removed).

  python playtest_fix.py <vmap in> <vmap out> <io.js> [addon content folder]      (after precompile_fix.py; the vmap must be skink52's current file)

- the pit at (824, 2432): the displaced underside of the pit brush had its flat nodraw back at z 205 and nodraw sides up to it, an invisible solid lid over
  the pit. skink52 deleted 19 of those faces in Hammer; the rest of that mesh goes too (its drawn side faces down, under the terrain mesh).
- the 6 bhop pads that killed (trigger_hurt 200, bhopfilter): 25 damage, never the last hit point, and back to the ramp before the pads
  (port_bhop_back). The hurts are removed, the io script does it; the pad boxes are read from the hurts, so pads moved in Hammer are right.
- waterfall materials see-through as in CS:GO (texture alpha 51 = 20 %): csgo_unlitgeneric needs F_BLEND_MODE 1. Scroll speed as skink52 left it.
"""
import json, os, re, sys
TOOLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
sys.path.insert(0, TOOLS)
import dmx, vmapedit as V, texfix

src, out, js_p = sys.argv[1:4]
m = V.Map(src)
MESH = b'CMapMesh'

# ---- lid over the pit
lid = [n for n in m.children(m.world) if m.type(n) == MESH and [round(v) for v in m.bounds(n)[0]] == [-640, 1920, -308]
       and [round(v) for v in m.bounds(n)[1]] == [2288, 2944, 205]]
assert len(lid) == 1, lid
m.remove_node(lid[0])

# ---- bhop pads
rows = []
for e in list(m.by_class('trigger_hurt')):
    if m.P(e, 'filtername') != 'bhopfilter': continue
    b = [m.bounds(n) for n in m.children(e) if m.type(n) == MESH]
    assert len(b) == 1
    rows.append({'name': 'active', 'mins': [round(v, 2) for v in b[0][0]], 'maxs': [round(v, 2) for v in b[0][1]], 'damage': 25.0, 'dest': 'port_bhop_back'})
    m.remove_node(e)
assert len(rows) == 6, len(rows)
assert not any(m.name(e) == 'port_bhop_back' for e in m.entities())
d = m.new_entity('info_teleport_destination', [2096, 184, 281], {'targetname': 'port_bhop_back'})
a = dmx.geta(m.E[d], b'angles'); a[2] = type(a[2])([0.0, 90.0, 0.0])
m.prune(); m.save(out)

js = open(js_p, encoding='utf-8').read()
old = re.findall(r'(?m)^    \{"name": "active", [^\n]*"damage": 200\.0\},\n', js)
assert len(old) == 6, len(old)
for k, line in enumerate(old): js = js.replace(line, ''.join('    %s,\n' % json.dumps(r) for r in rows) if k == 0 else '')
a = '''        if (t.damage !== undefined) pawn.TakeDamage({ damage: t.damage });
        else if (t.offset)'''
assert js.count(a) == 1
js = js.replace(a, '''        const hit = Math.min(t.damage ?? 0, pawn.GetHealth() - 1);   // never the last hit point
        if (hit > 0) pawn.TakeDamage({ damage: hit });
        if (t.offset)''')
js = js.replace('// offset: landmark teleport (position shifted, speed and view kept); dest alone: speed 0, the destination\'s view.',
                '// offset: landmark teleport (position shifted, speed and view kept); dest alone: speed 0, the destination\'s view. damage: the bhop pads (200 and no\n'
                '// teleport in CS:GO; skink52: 25 and back to the ramp).')
open(js_p, 'w', encoding='utf-8', newline='\n').write(js)

if len(sys.argv) > 4:
    for n in ('512', '1024'):
        p = os.path.join(sys.argv[4], 'materials', 'watersource', 'waterfall', 'waterfallfull_%s_clear.vmat' % n)
        t = open(p, encoding='utf-8').read(); new = t
        if 'F_TRANSLUCENT' not in t and 'F_BLEND_MODE' not in t: new = new.replace('csgo_unlitgeneric.vfx"', 'csgo_unlitgeneric.vfx"\n\tF_TRANSLUCENT 1', 1)
        new = texfix.unlit_blend(new)
        if 'TextureTranslucency' not in new:
            new = re.sub(r'(?m)^(\s*)(TextureColor "[^\n]*)\n', r'\1\2\n\1TextureTranslucency "materials/watersource/waterfall/waterfallfull_%s_clear_trans.png"\n' % n, new, count=1)
        assert 'F_BLEND_MODE 1' in new and 'TextureTranslucency' in new
        if new != t: open(p, 'w', encoding='utf-8', newline='\n').write(new); print('see-through:', os.path.basename(p))
print('pads', json.dumps(rows))
