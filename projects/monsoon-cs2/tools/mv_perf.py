"""mg_monsoon performance pass (round 7 K3, 22 Dec 2026): the last pass over the generated entities, after mv_entities. It adds, moves
and removes no entity and changes no collision; it only rewrites render keys that cost draws and buy nothing at the distances players see.

MV_PERF=0 turns the whole pass off (the map as before). Each part has its own switch:

  MV_PERF_UNFADE   (1) props whose fade ends at UNFADE_END (8,500 u) or later lose the fade
      A prop_static with a fade distance compiles to its own scene object and never merges; one without goes into an aggregate (one
      indirect draw per material, culled and LOD-switched per instance on the GPU). Measured on the deployed ov6 world node
      (maps/mg_monsoon.vpk, n0.vwnod_c): 4,890 faded prop_statics = 4,890 single scene objects; the 1,299 unfaded ones = 0 single
      objects, all inside 184 aggregates, their LOD setups kept (479 banyans: 25 draw calls). Valve's de_ancient, de_anubis and
      ar_shoots have no faded scene object at all. The 8,500-9,000 fade of the concealing foliage (mv_places FADE_MID) sits at the end
      of the fog, so it hides nearly nothing and costs one object each. Without it those plants never vanish: concealment only gains.
      2: also the families in UNFADE_FAMS (shorter fades, cheap far LODs: measured under UNFADE_K triangles drawn per object saved)
      0: off
  MV_PERF_LAMPS    (0) perf A8: 1 = the unshadowed light_omni2 lamps under LAMP_RANGE (tunnels, lanterns) become Static (directlight 1:
      fully baked) instead of Stationary (directlight 3: a dynamic light every frame). OFF by default: cs2-gotchas g-ee1ac8 (CS:GO
      ports): with Static lights only, weapons and player models are black; it asks for at least one Stationary light per sealed
      compartment, and the tunnels are sealed and lit by nothing else. Turn it on only for an in-game A/B of the hands and gun in both
      tunnels. The two briefing rooms (range 1,000) never change.
  MV_PERF_FXSHADOW (1) disableshadows 1 on the script's glowing pool props (tracers, mission rings, gun pips): light, not matter. 0: off
  MV_PERF_WIRE     (1) the concertina wire (WIRE_K; concertina_triple is 23,898 triangles at LOD0, 3,300 from 432 u) is lit by the light
      probes (bakelighting 0) and casts no sun shadow. Baked, every coil compiles to its own unique lightmapped mesh (cs2-gotchas:
      light-probe foliage, wire and props under 40 u), and a wire's shadow is thinner than a shadow-map texel. 0: off
  MV_PERF_RELIEF   (0) perf A1 (b) further: 1 = flat wall relief (RELIEF_K: panels, frames, caps, trims a hand deep, standing on a wall
      that casts the same shadow) casts no sun shadow past RELIEF_BAND (700 u) from where people walk; all = everywhere. Off by
      default: the gain is small (see REPORT) and near play the relief shadow is part of the look.

Perf A1 (c), "give every caster a fade", is deliberately not here: a new fade takes the prop out of its aggregate (see above).

build(W) is called by make_map.py after mv_entities.build. apply(ents, env) is the same pass on any list of CMapEntity elements.
    python mv_perf.py audit <map.vmap>             what is there: own-object props, water pieces, casters, runtime lights (reads only)
    python mv_perf.py apply <in.vmap> <out.vmap>   the pass on a finished vmap (for tests; never writes in place)
Simulated / not seen in game. AI-generated (Claude) for skink52.
"""
import os, sys, re
from collections import Counter

UNFADE_END = 8500.0          # MV_PERF_UNFADE=1: a fade that ends here or later goes
UNFADE_K = 800               # what UNFADE_FAMS was measured against (gen 9, 23 eyes x 24 yaws, LODs at 1080p, no occlusion)
UNFADE_FAMS = (              # MV_PERF_UNFADE=2: file-name keys (families whose far draw is cheap)
    'aztec_wall_stone_04_corner_180', 'rice_clump', 'aztec_fern_style_a_', 'aztec_fern_style_b_', 'aztec_fern_style_c_', 'hr_aztec_roots_edge',
    'foliage2_single_vine', 'bamboo_fence', 'zone_stake', 'fish_trap', 'nva_ammo_case')
UNFADE_FAMS_MIN = 3000.0     # ... and only where the fade ends at this or later (edge clusters, litter and debris keep their short fades)
LAMP_RANGE = 400.0
FXSHADOW_K = ('/mv_tracer.vmdl', '/mv_mission_ring.vmdl', '/mv_gunpip.vmdl')
WIRE_K = ('/concertina_triple.vmdl', '/concertina_coil.vmdl')
RELIEF_K = ('surface_deco', 'set2_deco_panel', 'set3_frame', 'trims_cap', 'trims_style_a', 'facade_a_crown', 'wall_02_trim')
RELIEF_BAND = 700.0


def _env(name, default): return os.environ.get(name, default).strip().lower()


def _f(v, d=0.0):
    try: return float(v)
    except (TypeError, ValueError): return d


def _get(p, k):
    v = p.get(k)
    return '' if v is None else str(v)


def _set(p, k, v):
    from dmx import T_STRING
    for a in p.attrs:
        if a[0] == k: a[2] = str(v); return
    p.attrs.append([k, T_STRING, str(v)])


def _drop(p, *keys):
    n = len(p.attrs); p.attrs[:] = [a for a in p.attrs if a[0] not in keys]
    return n - len(p.attrs)


def fam(model): return re.sub(r'_0\d$', '', model.split('/')[-1].rsplit('.', 1)[0])


def unfade(model, end, level):
    """does this prop lose its fade at this level?"""
    if level <= 0 or end <= 0: return False
    if end >= UNFADE_END: return True
    return level >= 2 and end >= UNFADE_FAMS_MIN and any(k in model.rsplit('/', 1)[-1] for k in UNFADE_FAMS)


def apply(ents, env=_env):
    """the pass on CMapEntity elements -> stats dict"""
    if env('MV_PERF', '1') == '0': return dict(off='MV_PERF=0')
    try: level = int(env('MV_PERF_UNFADE', '1'))
    except ValueError: level = 1
    lamps = env('MV_PERF_LAMPS', '0') != '0'; fxs = env('MV_PERF_FXSHADOW', '1') != '0'; relief = env('MV_PERF_RELIEF', '0'); wire = env('MV_PERF_WIRE', '1') != '0'
    st = Counter(); by = Counter(); rel = []
    for e in ents:
        p = e.get('entity_properties')
        if p is None: continue
        cls = _get(p, 'classname')
        if cls == 'prop_static':
            m = _get(p, 'model'); end = _f(p.get('fademaxdist')); st['props'] += 1
            if end > 0: st['own_objects_before'] += 1
            if unfade(m, end, level):
                _drop(p, 'fademindist', 'fademaxdist'); st['unfaded'] += 1; by[fam(m)] += 1; end = 0.0
            if end > 0: st['own_objects_after'] += 1
            if wire and m.endswith(WIRE_K):
                _set(p, 'bakelighting', '0'); _set(p, 'disableshadows', '1'); st['wire_probed_noshadow'] += 1
            if relief not in ('0', '') and _get(p, 'disableshadows') != '1' and any(k in m.lower() for k in RELIEF_K): rel.append((e, p, m))
        elif cls == 'light_omni2' and lamps and _get(p, 'directlight') == '3' and _get(p, 'castshadows') == '0' and 0 < _f(p.get('range')) < LAMP_RANGE:
            _set(p, 'directlight', '1'); st['lamps_static'] += 1
        elif cls == 'prop_dynamic' and fxs and _get(p, 'disableshadows') != '1' and _get(p, 'model').endswith(FXSHADOW_K):
            _set(p, 'disableshadows', '1'); st['fx_shadow_off'] += 1
    if rel:
        import mv_tint
        if relief == 'all': far = [True] * len(rel)
        else: far = [b > RELIEF_BAND for b in mv_tint.band_dist([r[0].get('origin')[0] for r in rel], [r[0].get('origin')[1] for r in rel])]
        for (e, p, m), k in zip(rel, far):
            if k: _set(p, 'disableshadows', '1'); st['relief_shadow_off'] += 1
    st = dict(st)
    if by: st['unfaded_by'] = dict(by.most_common(12))
    return st


def build(W=None):
    """make_map.py: every generated entity so far (vmaplib.new_children)"""
    import vmaplib
    st = apply([c for c in vmaplib.new_children if getattr(c, 'type', '') == 'CMapEntity'])
    print('mv_perf (round 7 K3): %s' % st)
    if 'own_objects_before' in st:
        print('  prop_static that compile to their own scene object (a fade): %d -> %d of %d' % (st['own_objects_before'], st.get('own_objects_after', 0), st['props']))
    return st


def _walk(node):
    for c in node.get('children') or []:
        if c.type == 'CMapEntity': yield c
        yield from _walk(c)


def audit(ents):
    c = Counter(); water = Counter(); fades = Counter()
    for e in ents:
        p = e.get('entity_properties')
        if p is None: continue
        cls = _get(p, 'classname')
        if cls == 'prop_static':
            c['prop_static'] += 1; end = _f(p.get('fademaxdist'))
            if end > 0: c['own_objects'] += 1; fades[int(end // 500 * 500)] += 1
            if _get(p, 'disableshadows') != '1': c['shadow_casters'] += 1
        elif cls == 'func_water':
            n = sum(1 for k in (e.get('children') or []) if k.type == 'CMapMesh'); c['water_pieces'] += n; water[n] += 1
        elif cls.startswith('light_') and cls != 'light_environment' and _get(p, 'directlight') in ('2', '3'): c['runtime_lights'] += 1
        elif cls == 'info_particle_system' and _get(p, 'start_active') == '1': c['particles_on'] += 1
    c = dict(c); c['single_draw_objects'] = c.get('own_objects', 0) + c.get('water_pieces', 0)
    return c, dict(sorted(fades.items())), dict(sorted(water.items()))


def main(argv):
    if len(argv) < 2 or argv[0] not in ('audit', 'apply'): print(__doc__); return 2
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dmx
    d = dmx.DMX.load(argv[1]); ents = list(_walk(d.root.get('world')))
    c, f, w = audit(ents); print('before: %s\n  fade ends (500-u bins): %s\n  func_water by pieces: %s' % (c, f, w))
    if argv[0] == 'apply':
        if len(argv) < 3 or os.path.abspath(argv[2]) == os.path.abspath(argv[1]): print('apply needs another output path'); return 2
        print('pass: %s' % apply(ents)); c, f, w = audit(ents); print('after: %s\n  fade ends: %s' % (c, f))
        d.save(argv[2]); print('-> ' + argv[2])
    return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
