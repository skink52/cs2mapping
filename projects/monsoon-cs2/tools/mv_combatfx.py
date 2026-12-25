"""mg_monsoon combat effects: the map and model half of src/45_combatfx.js (design/monsoon_combat/REPORT.md).

  python mv_combatfx.py list                       the pools: name, class, count, what they carry
  python mv_combatfx.py models <addon content dir> crater, muzzle flash and the two signal flares (run before make_map.py)
  python mv_combatfx.py ground <map.vmap | dump.txt.gz>   src/44_cfg_ground.js: which 128-u cells are under trees / on stone
  python mv_combatfx.py mock                       puts the pools into out/entities.json, so the mocks run with them before the next map

mv_entities.build() calls pools(). Every pool is optional for the script: it counts what the map has at round start, and a layer whose
pool is missing is left out. A prop pool is placed only when its model exists in the addon (else a warning), so a map built without
`models` is still valid. All emitters start inactive and all props are parked at PARK_Z.

Particles: stock CS2 effects this map already uses. No new .vpcf. AI-generated (Claude) for skink52; nothing here is compiled or seen in game.
"""
import gzip, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, '..', 'out')

P = 'info_particle_system'; S = 'point_soundevent'; D = 'prop_dynamic'; K = 'env_shake'
MODEL = 'models/mv/fx/%s/%s.vmdl'
m_ = lambda n: MODEL % (n, n)
# name (mv_cfx_<name>_<n>), class, count, effect / event / model / shake keys. The counts are the hard limits on what can be live.
POOLS = [
    ('dust', P, 8, 'particles/ambient_fx/copter_land_loop_1_dust_low.vpcf'),        # the dust ring: a loop, run for DUST_SECS
    ('dirt', P, 8, 'particles/ambient_fx/impact_dirt.vpcf'),                       # the upper half of the dirt column
    ('splash', P, 5, 'particles/water_impact/water_splash_02_continuous.vpcf'),     # a burst in the river: a loop, cut short
    ('leaves', P, 6, 'particles/environment/ambient_leaves_02.vpcf'),              # shaken out of the crowns
    ('smoke', P, 6, 'particles/burning_fx/barrel_burning_engine_smoke_dark.vpcf'),  # drifting smoke over a burst, from SMOKE_UP u up
    ('column', P, 3, 'particles/burning_fx/barrel_burning_engine_smoke_dark.vpcf'), # over a fight, from COLUMN.UP u up
    ('cough', P, 4, 'particles/burning_fx/barrel_burning_engine_smoke_dark.vpcf'),  # a hit helicopter's first smoke
    ('fire', P, 4, 'particles/burning_fx/env_fire_small.vpcf'),                    # a burning helicopter in the air
    ('wfire', P, 4, 'particles/burning_fx/env_fire_large.vpcf'),                   # its wreck
    ('snd_far', S, 4, 'mv.cfx_far'), ('snd_debris', S, 6, 'mv.cfx_debris'), ('snd_ring', S, 3, 'mv.cfx_ring'), ('snd_crack', S, 8, 'mv.cfx_crack'),
    ('shake_s', K, 6, dict(amplitude='3', radius='600', duration='0.6', frequency='40')),       # rockets, a gun going off beside you
    ('shake_f', K, 4, dict(amplitude='1.5', radius='2600', duration='1.0', frequency='14')),    # a shell some way off
    ('crater', D, 32, m_('mv_crater')), ('flash', D, 6, m_('mv_muzzle')), ('bflash', D, 3, m_('mv_muzzle')),
    ('flare_t', D, 1, m_('mv_flare_t')), ('flare_ct', D, 1, m_('mv_flare_ct')),
]


def table(pz):
    """-> [(name, class, (x, y, z), payload)], parked in rows of their own beside mv_entities' pools"""
    out = []
    for r, (nm, cls, n, what) in enumerate(POOLS):
        for k in range(n): out.append(('mv_cfx_%s_%d' % (nm, k + 1), cls, (-700.0 + 60.0 * k, 700.0 + 40.0 * r, pz - 200.0), what))
    return out


def pools(E, dyn, snd, fx, pz, addon):
    n, skipped = 0, set()
    for name, cls, pos, what in table(pz):
        if cls == P: fx(name, pos, what)
        elif cls == S: snd(name, pos, what)
        elif cls == K: E(K, pos, targetname=name, spawnflags='0', **what)
        elif os.path.exists(os.path.join(addon, what)): dyn(name, what, pos, disableshadows='1')
        else: skipped.add(what); continue
        n += 1
    if skipped: print('mv_combatfx: NOT placed, no model in %s: %s (run mv_combatfx.py models first)' % (addon, ', '.join(sorted(skipped))))
    print('mv_combatfx: %d pooled entities' % n)


# ---------------------------------------------------------------- models
def crater_mesh(seed=5, n=22):
    """a shell crater laid on the ground, 200 u across, under 5 u high: the ground can't be cut, so the hollow is faked. The floor's normals
    lean inward (it shades like a bowl), the thrown-out lip is real, its outer edge runs 5 u under the ground. -> V, N, F, UV"""
    import numpy as np
    rng = np.random.RandomState(seed); th = np.arange(n) * 2 * np.pi / n
    rings = [(14, 0.8, -0.25), (34, 0.9, -0.55), (50, 3.2, -0.45), (60, 4.8, 0.05), (74, 3.0, 0.35), (100, -5.0, 0.3)]    # r, z, how far the normal leans outward
    V = [(0, 0, 0.8)]; N = [(0, 0, 1)]
    for k, (r, z, lean) in enumerate(rings):
        j = rng.uniform(0.88, 1.12, n) if k > 1 else np.ones(n)
        zz = z * (rng.uniform(0.6, 1.15, n) if 1 < k < 5 else np.ones(n))
        for a in range(n):
            c, s = math.cos(th[a]), math.sin(th[a]); V.append((r * j[a] * c, r * j[a] * s, zz[a])); q = math.hypot(lean, 1); N.append((lean * c / q, lean * s / q, 1 / q))
    F = [(0, 1 + a, 1 + (a + 1) % n) for a in range(n)]
    for k in range(len(rings) - 1):
        o, p = 1 + k * n, 1 + (k + 1) * n
        for a in range(n): b = (a + 1) % n; F += [(o + a, p + a, p + b), (o + a, p + b, o + b)]
    V = np.array(V, float); return V, np.array(N, float), np.array(F, np.int64), V[:, :2] / 220.0 + 0.5


def crater_texture(path, size=256, seed=9):
    """our own picture: burnt floor, torn wet earth, a paler dry lip, clods and scorch rays"""
    import numpy as np
    from PIL import Image
    rng = np.random.RandomState(seed)
    def noise(c): return np.asarray(Image.fromarray((rng.uniform(0, 1, (c, c)) * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC), float) / 255
    g = (np.arange(size) + 0.5) / size - 0.5; X, Y = np.meshgrid(g, g); r = np.hypot(X, Y) * 220; a = np.arctan2(Y, X)
    f = 0.5 * noise(16) + 0.3 * noise(48) + 0.2 * noise(128)
    ray = 0.5 + 0.5 * np.sin(a * 11 + 5 * noise(6)) * noise(20)
    def mix(c0, c1, t): t = np.clip(t, 0, 1)[..., None]; return np.array(c0) * (1 - t) + np.array(c1) * t
    c = mix((20, 17, 14), (66, 50, 35), (r - 26 + 26 * (f - 0.5)) / 26)
    c = c * (1 - np.clip((r - 52 + 20 * (f - 0.5)) / 16, 0, 1)[..., None]) + mix((98, 78, 55), (74, 60, 42), (r - 66) / 34) * np.clip((r - 52 + 20 * (f - 0.5)) / 16, 0, 1)[..., None]
    c *= (0.62 + 0.76 * f)[..., None]; c *= (1 - 0.35 * ray * np.clip((r - 40) / 40, 0, 1))[..., None]
    os.makedirs(os.path.dirname(path), exist_ok=True); Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(path)


def models(addon):
    import numpy as np, fx_models as FX, geo, mv_ordnance as O
    from PIL import Image
    rel_m, rel_t, made = O.REL_M, O.REL_T, []
    # crater: a lit material of our own
    V, N, F, UV = crater_mesh(); m = geo.Mesh(); m.V, m.N, m.F = V, N, F
    mat = O.painted(addon, 'fx_crater', (90, 70, 50), 0.92); crater_texture(os.path.join(addon, rel_t, 'fx_crater_color.png'))
    made.append(FX.write(addon, rel_m, 'mv_crater', m, mat, uv=UV))
    # muzzle flash: a six-pointed star facing +x and two crossed tongues along it, 40 u long, both sides drawn
    def star(r0, r1, n=6): return [((r1 if k % 2 == 0 else r0) * math.cos(math.pi * k / n), (r1 if k % 2 == 0 else r0) * math.sin(math.pi * k / n)) for k in range(2 * n)]
    s = star(4.0, 11.0); parts = [FX.quads([(0, 0)] + s, [(0, 1 + k, 1 + (k + 1) % len(s)) for k in range(len(s))], 5.0, 'x')]
    for ax in (0, 1):
        q = FX.quads([(0, -3.0), (16, -6.0), (40, 0), (16, 6.0), (0, 3.0)], [(0, 1, 4), (1, 3, 4), (1, 2, 3)], 0.0, 'z')
        if ax: q.V = q.V[:, [0, 2, 1]]; q.N = q.N[:, [0, 2, 1]]
        parts.append(q)
    made.append(FX.write(addon, rel_m, 'mv_muzzle', FX.merge(parts), FX.emissive(addon, rel_t, 'fx_muzzle', (255, 190, 96), 24.0, O.COMMENT)))
    # signal flares, 16 u: green = PAVN, red = US
    for tg, rgb in (('t', (96, 255, 110)), ('ct', (255, 72, 56))):
        o = geo.Mesh(); r = 8.0; o.V = np.array([(r, 0, 0), (-r, 0, 0), (0, r, 0), (0, -r, 0), (0, 0, r), (0, 0, -r)], float); o.N = o.V / r
        o.F = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)], np.int64)
        made.append(FX.write(addon, rel_m, 'mv_flare_' + tg, o, FX.emissive(addon, rel_t, 'fx_flare_' + tg, rgb, 40.0, O.COMMENT)))
    import mv_atmos; made.append(mv_atmos.card_model(addon))          # the light shafts' card (fix round 23 Dec: no white line at its foot)
    for x in made: print('model', x)
    return made


# ---------------------------------------------------------------- what the ground is made of
TREE = re.compile(r'banyan_(large|medium|small)_0\d\.vmdl|rs_jungle_tree|rs_jungle_palm|rs_coconut_palm|/rubber_tree|palm_tree_|generic_tree_large|bamboo_clump|rs_bamboo_bundle')
CROWN = dict(large=420.0, medium=300.0)          # u from the trunk that still count as under the crown (others 190)
STONE = re.compile(r'aztec_(walls|stairs|trims|roofs|floors)/|khmer_|paving_slabs|/enclosure_wall|stock_lod/aztec_(wall|decotrim)')
X0, Y0, CELL, NX, NY = -6400.0, -5120.0, 128.0, 100, 80


def static_props(path):
    """[(model, x, y, scale)] of the map's static props, from a vmap (vmap_digest --dump is run on it) or a dump"""
    if path.endswith('.vmap'):
        import subprocess, tempfile
        t = os.path.join(tempfile.mkdtemp(), 'map.txt.gz'); subprocess.run([sys.executable, os.path.join(HERE, 'vmap_digest.py'), '--dump', path, t], check=True); path = t
    out = []
    for line in gzip.open(path, 'rt', encoding='utf-8'):
        c = line.split('\t')
        if len(c) > 6 and c[1] == 'prop_static' and c[3]: x, y, _ = map(float, c[4].split()); out.append((c[3], x, y, float(c[6].split()[0])))
    return out


def ground(path):
    pr = static_props(path); trees = []; stone = {}
    for mdl, x, y, s in pr:
        t = TREE.search(mdl)
        if t and '_vines' not in mdl: trees.append((x, y, CROWN.get(t.group(1) or '', 190.0) * s))
        elif STONE.search(mdl) and 'aztec_stairs_02_rock' not in mdl and 'river_rock' not in mdl:
            c = (int((x - X0) // CELL), int((y - Y0) // CELL)); stone[c] = stone.get(c, 0) + 1
    digits, count = '', {0: 0, 1: 0, 2: 0}
    cells = []
    for j in range(NY):
        for i in range(NX):
            cx, cy = X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL
            near = sum(stone.get((i + a, j + b), 0) for a in (-1, 0, 1) for b in (-1, 0, 1))
            v = 2 if stone.get((i, j), 0) >= 2 or near >= 6 else 1 if any((cx - x) ** 2 + (cy - y) ** 2 < r * r for x, y, r in trees) else 0
            cells.append(v); count[v] += 1
    digits = ''.join('%x' % (cells[k] * 4 + cells[k + 1]) for k in range(0, len(cells), 2))
    p = os.path.join(HERE, '..', 'src', '44_cfg_ground.js')
    open(p, 'w', newline='\n').write('// ------------------------------------------------------------------ 44_cfg_ground: generated by tools/mv_combatfx.py ground. Do not edit.\n'
        '// what a burst lands on, one 128-u cell each, two cells a hex digit (first cell x 4): 0 open earth, 1 under trees, 2 stone. Rows from y0 up.\n'
        '// From %d trees and %d stone pieces of the map; water and the bridge deck are worked out in 45_combatfx.js.\n'
        'const CFX_GROUND = { x0: %d, y0: %d, cell: %d, nx: %d, ny: %d, d: "%s" };\n' % (len(trees), sum(stone.values()), X0, Y0, CELL, NX, NY, digits))
    print('ground: %d trees, %d stone pieces; cells open %d, trees %d, stone %d -> %s' % (len(trees), sum(stone.values()), count[0], count[1], count[2], os.path.normpath(p)))
    return cells


def mock():
    p = os.path.join(OUT, 'entities.json'); raw = open(p, encoding='utf-8', newline='').read(); ents = [e for e in json.loads(raw) if not (e.get('name') or '').startswith('mv_cfx_')]
    pz = json.load(open(os.path.join(OUT, 'layout.json')))['map']['park_z']
    for name, cls, pos, what in table(pz):
        e = dict(name=name, cls=cls, origin=list(pos), angles=[0.0, 0.0, 0.0])
        if cls == D: e['model'] = what
        ents.append(e)
    open(p, 'w', encoding='utf-8', newline='\r\n' if '\r\n' in raw else '\n').write(json.dumps(ents, indent=0) + ('\n' if raw.endswith('\n') else ''))
    print('mock: %d entities, %d of them mv_cfx_*' % (len(ents), len(table(pz))))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['models'] and len(a) == 2: models(a[1])
    elif a[:1] == ['ground'] and len(a) == 2: ground(a[1])
    elif a[:1] == ['mock']: mock()
    elif a[:1] == ['list']:
        for nm, cls, n, what in POOLS: print('mv_cfx_%-11s %-22s x%-3d %s' % (nm + '_N', cls, n, what if isinstance(what, str) else ' '.join('%s %s' % i for i in what.items())))
        print(sum(p[2] for p in POOLS), 'entities')
    else: print(__doc__); sys.exit(1)
