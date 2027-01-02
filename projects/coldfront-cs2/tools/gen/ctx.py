"""ctx.py: the shared context object C of the mg_coldfront generator (see PLAN.md for the rules and an example of each call).

It loads the layout and its height raster, opens the template map, and is the only place that writes meshes, entities and props:
every module calls C.mesh / C.ent / C.brush / C.prop / C.dyn and registers what is solid with C.solid. Materials and models go by a short key;
the tables below hold stock CS2 paths and every path is looked up in the install's pak listing before the run starts.
Reads create/ and tools/ of the repo, writes only under D:/work/warfare3/gen. AI-generated (Claude) for skink52."""
import hashlib, json, math, os, pickle, random, re, sys, time, types, uuid
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); PROJECT = os.path.dirname(os.path.dirname(HERE)); REPO = os.path.dirname(os.path.dirname(PROJECT))
for _p in (PROJECT + '/tools', REPO + '/tools', REPO + '/create', HERE): sys.path.insert(0, _p.replace('\\', '/'))     # create/ before tools/: its dmx.py must win
GEN = os.environ.get('COLDFRONT_GEN', 'D:/work/warfare3/gen'); NAME = 'mg_coldfront'; GROUP = 'coldfront_gen'
CS2 = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive')
TEMPLATE = CS2 + '/content/csgo_addons/addon_template/maps/xxx_mapname_xxx.vmap'
LAYOUT = PROJECT + '/data/layout_blockout.json'
import numpy as np
import dmx, vmaplib, vmesh, vmapgen as G, primitives as P, vpkdir
import own_addon
import shapes as S

# ---------------------------------------------------------------- what a key stands for
DEV = 'materials/dev/'
GREY = {'floor': (DEV + 'gray_grid_8.vmat', 512, 8), 'road': (DEV + 'black_grid_8.vmat', 512, 8), 'wall': (DEV + 'dev_measuregeneric01b.vmat', 128, 2),
        # (path, pixels, cells): one cell = 40 u, from lab/map/make_map.py
        'part': (DEV + 'dev_measuregeneric01.vmat', 128, 2), 'low': (DEV + 'dev_measuregeneric01c.vmat', 128, 2)}
T = 'materials/tools/'
TOOL = {'clip': T + 'toolsplayerclip.vmat', 'nodraw': T + 'toolsnodraw.vmat', 'sky': T + 'toolsskybox.vmat', 'trigger': T + 'toolstrigger.vmat',
    'nav': T + 'toolsnavattribute.vmat',
        'lmres': T + 'toolslightmapres.vmat', 'grenadeclip': T + 'toolsgrenadeclip.vmat', 'bulletclip': T + 'toolsblockbullets_cs.vmat', 'black': T + 'toolsblack.vmat'}
# key: (stock material, world units one picture covers, grey stand-in). A builder adds a row here, never a path in his module.
O, CB, HC, TR = 'materials/de_overpass/', 'materials/cbble/', 'materials/concrete/hr_c/', 'materials/de_train/hr_train_s2/'
AN, WP = 'materials/de_ancient/', 'materials/wood/planks/'
MATS = {
    'field': (O + 'nature/wild_grass_1.vmat', 256, 'floor'), 'meadow': (O + 'nature/wild_grass_2.vmat', 256, 'floor'),
    'far': (O + 'nature/wild_grass_1.vmat', 512, 'floor'), 'asphalt': (O + 'asphalt/asphalt_road_worn_01.vmat', 256, 'road'),
    'cobble': (O + 'ground/cobblestone_ground_1.vmat', 192, 'road'), 'slab': (O + 'ground/concrete_slabs_mud_1.vmat', 256, 'road'),
    'dirt': (AN + 'hr_ancient_ground_mud_03_wet.vmat', 256, 'road'), 'ballast': (TR + 'rock/hrts2_rock_ballast_01.vmat', 192, 'low'),
    'sett': (O + 'ground/cobblestone_ground_2.vmat', 192, 'road'), 'plaster': (CB + 'plaster/cbble_painted_plaster_1.vmat', 256, 'wall'),
    'plaster_b': (CB + 'plaster/cbble_painted_plaster_1c.vmat', 256, 'wall'), 'brick': (CB + 'brick_wall_11/brick_wall_11a.vmat', 192, 'wall'),
    'panel': (HC + 'hr_concrete_wall_001.vmat', 256, 'wall'), 'stone': (O + 'brick/cobblestone_wall_1.vmat', 192, 'wall'),
    'tile': (CB + 'roof_tile_1/roof_tile_1a.vmat', 192, 'part'), 'roof_flat': (HC + 'hr_concrete_floor_001.vmat', 256, 'part'),
    'corrugated': (O + 'metal/metal_corrugated_1.vmat', 192, 'part'), 'boards': (WP + 'wood_planks_worn_01.vmat', 128, 'part'),
    'floor_in': (WP + 'wood_planks_clean_01.vmat', 128, 'floor'), 'cellar': (O + 'brick/cobblestone_wall_2.vmat', 192, 'wall'),
    'cover': (WP + 'wood_planks_worn_01.vmat', 96, 'part'), 'salt': (HC + 'hr_concrete_wall_painted_001.vmat', 512, None),
    'bark': (WP + 'wood_planks_worn_01.vmat', 64, 'part'), 'crown': (O + 'nature/wild_grass_2.vmat', 128, 'low'),
    'iron': (O + 'metal/rusty_metal_1.vmat', 128, 'road'), 'paint': (HC + 'hr_concrete_wall_painted_001.vmat', 256, 'wall'),          # lamps, masts | marks on the ground
    'gully': (HC + 'hr_concrete_wall_001.vmat', 512, None), 'spruce': (O + 'nature/wild_grass_2.vmat', 256, 'road'),              # 3D sky: grey streaks, woods. Salt is white in the grey look too: the mountain must be judged in the first compile
    'stubble': ('materials/de_inferno/background/inferno_background_dirt_grass_dry_blend_01.vmat', 512, 'floor'), 'furrow': (O + 'nature/dirt_ground_1.vmat', 512, 'low'),     # 3D sky: fields
    'glow': ('materials/models/props/de_nuke/light_red1_on.vmat', 64, None),                            # the lamp on the crest of the white mountain
    'water': ('materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat', 512, None),
}      # 'water' carries the water tags a func_water needs (monsoon mv_terrain.WATER_STILL), so it has no grey stand-in
SKYNAME = 'materials/skybox/sky_overcast_01.vmat'; VPOST = 'lighting/postprocessing/basepostprocess_filmic.vpost'
# role: (our model, stock stand-in). C.model(role) picks: with --own ours, when tools/own_addon.py has staged every part of that machine, else the stand-in.
# what belongs together is all ours or all stock: one tank, one gunship, one gun, or rack + tubes + rounds (KIT)
OWN, OWN2 = 'models/coldfront/', 'models/cf/'               # tanks and map models | gunships, guns, launchers: the paths in models/*/parts.json
BOX, DRUM = 'models/generic/crate_wooden_01/crate_wooden_01_a.vmdl', 'models/generic/barrel_kit_01/barrel_01_a.vmdl'
SHELL_ = 'models/generic/ammo_artillery_01/ammo_artillery_small_01.vmdl'
APC, MISSILE = 'models/props/de_inferno/hr_i/inferno_apc/inferno_apc.vmdl', 'models/generic/missile_01/missile_01.vmdl'
PLANE = 'models/vehicles/airplane_medium_01/airplane_medium_01_landed.vmdl'
TURRET = 'models/vehicles/tank_monument_01/tank_monument_01_turret.vmdl'              # hull and turret as in the lab map
_POLE = 'models/props_fairgrounds/fairgrounds_flagpole01.vmdl'                       # our flag (tools/flag_models.py) is a mast, one for roofs and a loose cloth: play.py takes all three or none. The stand-in has its cloth on it
def _no_lone(old):
    """vmesh.polymesh_open without corners that no face uses: one of them can hang the compiler's map load, and check_mesh calls the mesh bad. Every builder goes through here"""
    def f(verts, faces, face_mats, *a, **k):
        used = sorted({int(i) for q in faces for i in q})
        if len(used) < len(verts):
            new = {o: i for i, o in enumerate(used)}; verts = [verts[o] for o in used]; faces = [[new[int(i)] for i in q] for q in faces]
            for n in ('paint', 'tint'):
                if k.get(n) is not None: k[n] = np.asarray(k[n])[used]
        return old(verts, faces, face_mats, *a, **k)
    f.no_lone = 1; return f


if not hasattr(vmesh.polymesh_open, 'no_lone'): vmesh.polymesh_open = _no_lone(vmesh.polymesh_open)

MODELS = {'pole': (OWN + 'cf_flag/cf_flag_mast.vmdl', _POLE), 'pole_roof': (OWN + 'cf_flag/cf_flag_roof.vmdl', _POLE), 'pole_cloth': (OWN + 'cf_flag/cf_flag_cloth.vmdl', _POLE), 'tree': ('models/foliage/trees/maple/maple_01/maple_tree_01.vmdl',) * 2}
for _q, _m in dict(shell=SHELL_, mine=DRUM, tracer=SHELL_, crate=BOX, medbox=BOX).items(): MODELS[_q] = (OWN + 'cf_%s.vmdl' % _q, _m)
MODELS['rack'] = (OWN2 + 'cf_rack/cf_rack_rack.vmdl', BOX)
for _s in 'we':
    for _k, _n, _r in (('at', 'cf_at_', 'rocket'), ('aa', 'cf_aa_msl_', 'missile')):                    # tube on the rack, round in the air, unfired tube on the ground
        for _q, _p, _m in (('tube_%s_' % _k, 'racked', SHELL_), (_r + '_', _r, MISSILE), ('pickup_%s_' % _k, 'tube', SHELL_)):
            MODELS[_q + _s] = (OWN2 + '%s%s/%s%s_%s.vmdl' % (_n, _s, _n, _s, _p), _m)
for _s, _hull in (('w', APC), ('e', APC)):
    for _q, _m in (('hull', _hull), ('turret', TURRET), ('barrel', MISSILE), ('roof_mg', SHELL_), ('track_l', SHELL_), ('track_r', SHELL_), ('wreck', _hull)):
        MODELS['tank_%s_%s' % (_s, _q)] = (OWN + 'cf_tank_%s/cf_tank_%s_%s.vmdl' % (_s, _s, _q), _m)
    for _q, _m in (('body', PLANE), ('prop', DRUM), ('gun_25', SHELL_), ('gun_40', SHELL_), ('gun_105', SHELL_), ('gunner_station', DRUM), ('wreck_tail', BOX), ('wreck_wing', BOX), ('wreck_engine', DRUM)):
        MODELS['gunship_%s_%s' % (_s, _q)] = (OWN2 + 'gunship/cf_gunship_%s/cf_gunship_%s_%s.vmdl' % (_s, _s, _q), _m)
    for _q, _m in (('base', BOX), ('mount', DRUM), ('guns', SHELL_), ('belt', SHELL_)): MODELS['aa_%s_%s' % (_s, _q)] = (OWN2 + 'cf_aa_%s/cf_aa_%s_%s.vmdl' % (_s, _s, _q), _m)
for _s in 'we':
    for _q in ('body', 'fork', 'wheel', 'stand'): MODELS['bike_%s_%s' % (_s, _q)] = (OWN + 'bikes/cf_bike_%s_%s.vmdl' % (_s, _q), SHELL_)
for _s in 'we': MODELS['bike_rig_' + _s] = (OWN + 'rider/cfr_ride_%s/cfr_ride_%s.vmdl' % (_s, _s), SHELL_)      # a riding pose for every steer angle: models/bikes/rider/rigs.mjs
MODELS['bike_hit'] = (OWN + 'bikes/cf_bike_hit.vmdl', SHELL_)      # placed only when all of them are staged (play.bikes)
KIT = re.compile(r'(?:tank|gunship|aa)_[we](?=_)|rack|(?:tube|pickup)_a[ta](?=_)|rocket(?=_)|missile(?=_)')
FX = {'boom': 'particles/explosions_fx/explosion_basic.vpcf', 'smoke': 'particles/burning_fx/barrel_burning_engine_smoke_dark.vpcf',
    'fire': 'particles/burning_fx/env_fire_large_smoke.vpcf', 'muzzle': 'particles/weapons/cs_weapon_fx/weapon_muzzle_flash_huntingrifle.vpcf',
      'trail': 'particles/burning_fx/gas_canister_trail.vpcf', 'dust': 'particles/ambient_fx/copter_land_loop_1_dust_low.vpcf', 'flare': 'particles/explosions_fx/explosion_hegrenade_brief.vpcf',
      'torch': 'particles/burning_fx/env_fire_tiny.vpcf'}
# our own particles (tools/own_addon.py source fx). They go in all together or not at all: without their entities the script plays cf_fx_muzzle, as before
FX_OWN = {'shot_w': 'particles/coldfront/cf_tank_shot_w.vpcf', 'shot_e': 'particles/coldfront/cf_tank_shot_e.vpcf', 'shotdust': 'particles/coldfront/cf_tank_shot_dust.vpcf', 'shotpave': 'particles/coldfront/cf_tank_shot_dust_pave.vpcf', 'shelltrail': 'particles/coldfront/cf_shell_trail.vpcf'}
# a hit tank (models/tanks/burn_fx.py), each with the stock effect that stands in for it
FX_BURN = {'tankthin': ('particles/coldfront/cf_tank_thin.vpcf', 'smoke'), 'tankdark': ('particles/coldfront/cf_tank_dark.vpcf', 'smoke'), 'tankburn': ('particles/coldfront/cf_tank_burn.vpcf', 'fire'), 'tankdeath': ('particles/coldfront/cf_tank_death.vpcf', 'boom')}
# SUPPORT's blowtorch, endless until the script stops it. Not one of FX_OWN: were it missing there, the tank gun's effects would go too. Not staged: the small stock fire in FX
FX_TORCH = 'particles/coldfront/cf_torch_work.vpcf'
# what a layer means: baked = lightmapped, visexclude = does not hide anything (detail), physics none = nothing touches it
LAYERS = {'world': dict(bake=True, shadows=True, visexclude=False), 'detail': dict(bake=True, shadows=True, visexclude=True),
    'deco': dict(bake=True, shadows=False, visexclude=True, physics='none'),
          'clip': dict(bake=False, shadows=False, visexclude=True), 'unlit': dict(bake=False, shadows=False, visexclude=True)}
FIELDS = ('ground', 'deck', 'water', 'road', 'surf', 'tank_block', 'foot_block', 'tclear', 'inb', 'lo', 'slo', 'shi', 'X', 'Y', 'slope')


def sha(*paths):
    h = hashlib.sha1()
    for p in paths:
        with open(p, 'rb') as f: h.update(f.read())
    return h.hexdigest()[:16]


_ONE = []


def one_at_a_time():
    """while the file <COLDFRONT_WORK>/ONE_AT_A_TIME is there, only one generator, picture or check of this project runs on the PC; the others wait here and say so. Windows gives the turn back when the process ends"""
    f = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/ONE_AT_A_TIME'
    if os.name != 'nt' or _ONE or not os.path.exists(f): return
    import ctypes, time
    k = ctypes.WinDLL('kernel32'); k.CreateMutexW.restype = ctypes.c_void_p; h = ctypes.c_void_p(k.CreateMutexW(None, False, 'coldfront_one_at_a_time')); t = time.time(); n = 0
    while k.WaitForSingleObject(h, 5000) not in (0, 0x80) and os.path.exists(f):
        n += 1
        if n % 6 == 1: print('waiting for my turn (ONE_AT_A_TIME), %d s' % (time.time() - t), flush=True)
    _ONE.append(h)


def polite():
    """below normal priority for this process. Undoes what importing layout_core does to it: idle priority, pinned to the last two cores, where three builders would
    crawl on top of each other. The generator is one thread, and OMP_NUM_THREADS=2 holds numpy to two"""
    if os.name != 'nt': return
    import ctypes
    k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = ctypes.c_void_p; h = ctypes.c_void_p(k.GetCurrentProcess())
    k.SetPriorityClass(h, 0x4000); k.SetProcessAffinityMask(h, ctypes.c_size_t((1 << (os.cpu_count() or 4)) - 1))


def load_raster(path, log):
    """the 8 u raster of tools/layout_core.py, kept in <gen>/cache so that a run does not wait for the layout tools' one slot"""
    core = PROJECT + '/tools/layout_core.py'; key = sha(path, core, REPO + '/create/movement.py'); keep = os.environ.get('CF_RASTERS', 'F:/CS2Offload/coldfront_work_20261228/raster_cache'); keep = keep if os.path.isdir(keep) else GEN + '/cache'; base = '%s/raster_%s' % (keep, key); fresh = os.path.exists(base + '.pkl')
    if fresh: os.environ['COLDFRONT_SLOT_HELD'] = '1'                  # nothing heavy follows: only the helper functions of the module are used
    import layout_core as LC
    if fresh: polite()
    L = LC.Layout(path)
    for w in L.d['walls']:                                                                                    # holes that a cracked section fills (breaks.py)
        if w.get('breach'): w['gaps'] = list(w.get('gaps') or []) + [[*g[:3], 'breach'] for g in w['breach']]
    if not fresh:
        t = time.time(); R = LC.Raster(L); d2 = json.loads(json.dumps(L.d)); d2['terrain']['plateaus'] = [p for p in d2['terrain'].get('plateaus', []) if p.get('blend', 256) >= 16]
        R2 = LC.Raster(LC.Layout(d2))
        os.makedirs(keep, exist_ok=True); A = {k: getattr(R, k) for k in FIELDS if k not in 'XY'}; A['sheet'] = R2.ground
        np.savez(base + '.npz', **A)
        with open(base + '.pkl', 'wb') as f:
            pickle.dump(dict(x0=float(R.x0), y0=float(R.y0), cell=R.cell, nx=R.nx, ny=R.ny, bz=R.bz, items=R.items, windows=R.windows,
                sharp=[p for p in L.d['terrain'].get('plateaus', []) if p.get('blend', 256) < 16]), f)
        log('  raster made in %.1f s -> %s' % (time.time() - t, base))
    with open(base + '.pkl', 'rb') as f: R = types.SimpleNamespace(**pickle.load(f))
    with np.load(base + '.npz') as z: R.__dict__.update({k: z[k] for k in z.files})
    R.xs = R.x0 + (np.arange(R.nx) + 0.5) * R.cell; R.ys = R.y0 + (np.arange(R.ny) + 0.5) * R.cell; return L, R, LC


def pak_listing():
    """set of the compiled files of the install's two paks, without the _c"""
    return {p[:-2] for k in ('csgo', 'core') for p in vpkdir.read_dir('%s/game/%s/pak01_dir.vpk' % (CS2, k)) if p.endswith('_c')}


class Ctx:
    """C. Fields: L (layout_core.Layout), d (its dict), R (raster: arrays [row y, column x]), S (shapes), look ('grey' or 'full'), T (terrain mesh, after ground.plan),
    holes (convex polygons cut out of the terrain), solids, floors, keep (kept-clear places), stats, notes (what a module wants to say in the report)"""

    def __init__(self, layout=LAYOUT, out=GEN, look='grey', own=False, log=print):
        one_at_a_time()
        self.t0 = time.time(); self.log = log; self.look = look; self.own = own; self.out = out.replace('\\', '/'); self.S = S; self.G = G; self.P = P; self.name = NAME
        self.group = GROUP
        os.makedirs(self.out, exist_ok=True); self.L, self.R, self.core = load_raster(layout, log); self.d = self.L.d; self.layout_path = layout
        s = self.d['shell']; b = [v / 512.0 for v in s['box']]                # the design's box on whole terrain tiles
        lo, hi = [math.floor(v) * 512.0 for v in b[:2]], [math.ceil(v) * 512.0 for v in b[2:]]; self.shell = (*lo, float(s.get('bottom', -1100)), *hi, float(s.get('top', 4300)))
        self.pak = pak_listing()
        asked = [m[0] for m in MATS.values()] + [g[0] for g in GREY.values()] + list(TOOL.values()) + [m[1] for m in MODELS.values()] + list(FX.values()) + [SKYNAME, VPOST]
        self.missing = sorted({p for p in asked if p not in self.pak})
        if self.missing: raise SystemExit('not in the install: ' + ', '.join(self.missing))
        self.map = G.open_map(TEMPLATE, self.out + '/content'); vmaplib.rng.seed(1337); self._old = {id(e) for e in vmaplib.walk(self.map.root, set())}
        for p, px, _ in GREY.values(): vmesh.TEX_SIZE[p] = (px, px)
        for k in TOOL.values(): vmesh.TEX_SIZE[k] = (64, 64)
        vmesh.TEX_SIZE[TOOL['sky']] = (128, 128); self.T = None; self.holes, self.solids, self.floors, self.keep, self.notes, self.bad = [], [], [], [], [], []
        self.stats, self.names, self._hash, self._khash, self._tiles, self._n = {}, {}, {}, {}, {}, {}; self.ours = self._ours() if own else set()
        miss = sorted(set(FX_OWN.values()) - own_addon.staged()) if own else ['no --own']; self.own_fx = not miss; self.own_torch = own and FX_TORCH in own_addon.staged(); self.own_burn = own and {q for q, _ in FX_BURN.values()} <= set(own_addon.staged())
        if own and miss: self.notes.append('stock muzzle flash for the tanks: %s not in %s' % (miss[0].split('/')[-1], own_addon.OUT))
        if own and not self.own_torch: self.notes.append('small stock fire for the blowtorch: %s not in %s' % (FX_TORCH.split('/')[-1], own_addon.OUT))

    def _ours(self):
        """roles whose own model is staged (tools/own_addon.py), whole machines only; the rest keep their stand-in and are noted"""
        have = own_addon.staged(); sets = {}; out = set()
        for r in MODELS:
            m = KIT.match(r); k = m[0] if m else r; sets.setdefault(k if k[:4] in ('tank', 'guns', 'aa_w', 'aa_e') else 'launchers' if m else r, []).append(r)
        for k, R in sorted(sets.items()):
            miss = [r for r in R if MODELS[r][0] not in have and MODELS[r][0] not in self.pak]
            if miss: self.notes.append('stock model for %s: %s not in %s' % (k, MODELS[miss[0]][0].split('/')[-1], own_addon.OUT))
            else: out.update(R)
        return out

    # ------------------------------------------------ chance and height
    def rng(self, name):
        """own random numbers for a pass: the same name gives the same numbers whatever the other passes do"""
        return random.Random('coldfront/1/' + name)

    def _bil(self, A, x, y):
        R = self.R; u = np.clip((np.asarray(x, float) - R.x0) / R.cell - 0.5, 0, R.nx - 1.001); v = np.clip((np.asarray(y, float) - R.y0) / R.cell - 0.5, 0, R.ny - 1.001)
        i, j = u.astype(int), v.astype(int); a, b = u - i, v - j
        return A[j, i] * (1 - a) * (1 - b) + A[j, i + 1] * a * (1 - b) + A[j + 1, i] * (1 - a) * b + A[j + 1, i + 1] * a * b

    def ground(self, x, y):
        """design height of the ground, numbers or arrays (no pits, no floors, no bridge)"""
        z = self._bil(self.R.sheet, x, y); return float(z) if np.ndim(z) == 0 else z

    def surf(self, x, y):
        """height of the terrain mesh itself at one point: what a thing must stand on"""
        T = self.T
        if T is None: return self.ground(x, y)
        t = T.tile; tx, ty = int(math.floor(x / t) * t), int(math.floor(y / t) * t)
        if (tx, ty) not in T.tiles: return self.ground(x, y)
        if (tx, ty) not in self._tiles: self._tiles[(tx, ty)] = T.grid(tx, ty)[2]
        r = T.tiles[(tx, ty)]; Z = self._tiles[(tx, ty)]; u, v = (x - tx) / r, (y - ty) / r; i, j = min(int(u), Z.shape[0] - 2), min(int(v), Z.shape[1] - 2); a, b = u - i, v - j
        return float(Z[i, j] * (1 - a) * (1 - b) + Z[i + 1, j] * a * (1 - b) + Z[i, j + 1] * (1 - a) * b + Z[i + 1, j + 1] * a * b)

    def low(self, poly, step=48.0):
        """lowest and highest terrain height under a footprint"""
        z = [self.surf(*q) for q in poly]; n = len(poly)
        z += [self.surf(poly[i - 1][0] + (poly[i][0] - poly[i - 1][0]) * k / m, poly[i - 1][1] + (poly[i][1] - poly[i - 1][1]) * k / m)
                                                                 for i in range(n) for m in [int(math.dist(poly[i - 1], poly[i]) / step) + 1] for k in range(1, m)]
        return min(z), max(z)

    def stand(self, x, y, below=None, half=16.0):
        """feet height for a man at x, y: the highest terrain or floor under his hull; floors above `below` (default: 72 u over the ground) are ignored"""
        below = self.surf(x, y) + 72 if below is None else below; q = [(x + a, y + b) for a in (-half, 0, half) for b in (-half, 0, half)]; z = max(self.surf(*p) for p in q)
        if any(S.inside(x, y, h) for h in self.holes): z = -1e9
        for p, zz, _ in self.floors:
            f = zz(x, y) if callable(zz) else zz
            if f <= below and S.dist(x, y, p) < half: z = max(z, f)
        return z

    # ------------------------------------------------ who stands where
    def solid(self, poly, z0, z1, tag, kind='world'):
        """something a man or a hull runs into: plan polygon, bottom, top. kind world / detail / clip"""
        poly = [(float(q[0]), float(q[1])) for q in poly]; k = len(self.solids); self.solids.append((poly, float(z0), float(z1), tag, kind)); self._put(self._hash, poly, k)
        return k

    def _put(self, H, poly, k):
        b = S.bounds(poly)
        for i in range(int(b[0] // 256), int(b[2] // 256) + 1):
            for j in range(int(b[1] // 256), int(b[3] // 256) + 1): H.setdefault((i, j), []).append(k)

    def _near(self, H, b):
        return sorted({k for i in range(int(b[0] // 256), int(b[2] // 256) + 1) for j in range(int(b[1] // 256), int(b[3] // 256) + 1) for k in H.get((i, j), ())})

    def hit(self, x, y, z0, z1, r=17.0, kinds=('world', 'detail', 'clip')):
        """tag of the first solid within r of a point between z0 and z1, or None"""
        for k in self._near(self._hash, (x - r, y - r, x + r, y + r)):
            p, a, b, tag, kind = self.solids[k]
            if a < z1 and b > z0 and kind in kinds and S.dist(x, y, p) < r: return tag
        return None

    def hits(self, poly, z0, z1, kinds=('world', 'detail', 'clip'), skip=()):
        """tags of every solid a footprint runs into"""
        return [s[3] for k in self._near(self._hash, S.bounds(poly)) for s in [self.solids[k]] if s[1] < z1 and s[2] > z0 and s[4] in kinds and s[3] not in skip and S.touch(poly,
            s[0])]

    def floor(self, poly, z, tag):
        """a walk surface that is not the terrain: z is a number or a function of (x, y)"""
        self.floors.append(([(float(q[0]), float(q[1])) for q in poly], z, tag))

    def reserve(self, poly, tag):
        """keep a place free of dressing (spawns, racks, tank lanes ...): register it in plan(), before anybody builds"""
        poly = [(float(q[0]), float(q[1])) for q in poly]; self.keep.append((poly, tag)); self._put(self._khash, poly, len(self.keep) - 1)

    def may_dress(self, poly, h=64.0, z=None):
        """None if a thing with this footprint may stand here, else what is in the way: a solid, a reserved place, a hole or the edge of the map"""
        z = self.surf(*S.centre(poly)) if z is None else z; b = S.bounds(poly)
        for k in self._near(self._khash, b):
            if S.touch(poly, self.keep[k][0]): return 'reserved: ' + self.keep[k][1]
        if any(S.touch(poly, h_) for h_ in self.holes): return 'hole'
        if not S.inside(*S.centre(poly), self.d['boundary']): return 'outside'
        t = self.hits(poly, z + 1, z + h); return t[0] if t else None

    # ------------------------------------------------ writing
    def mat(self, key):
        """(path, world units a texel) of a material key; a full path passes through at 0.25"""
        if key.startswith('materials/'): return key, 0.25
        if key in TOOL: return TOOL[key], 1.0
        path, units, grey = MATS[key]
        if self.look == 'grey' and grey: p, px, cells = GREY[grey]; return p, 40.0 * cells / px
        return path, units / float(vmesh.tex_size(path)[0])

    def model(self, role):
        ours, stock = MODELS[role]; return ours if role in self.ours else stock

    def _count(self, k, n=1): self.stats[k] = self.stats.get(k, 0) + n

    def key(self, key, cls=''):
        """a key not used before: 'a', then 'a#2' ..."""
        n = self._n[key] = self._n.get(key, 0) + 1; return key if n == 1 else '%s#%d' % (key, n)

    def mesh(self, shape, layer='world', key=None, closed=True, smooth=None, vnormal=None, attach=True):
        """write one mesh. shape = (verts, faces, material keys); layer = a LAYERS name; key = stable name of the node, unique ('town/N1/body').
        closed shapes are checked for open edges and winding; a faulty one is left out and listed in C.bad, so one mistake does not cost the run."""
        assert key, 'a mesh needs a key'
        if not shape or not shape[1]: self.bad.append('%s: empty' % key); return None
        v, f, m = shape; v = [tuple(round(float(c), 5) for c in q) for q in v]
        if closed:
            p = P.check((v, f, m))
            if p: self.bad.append('%s: %s' % (key, p[0])); return None
        w = {k: self.mat(k) for k in sorted(set(m))}; tool = all(k in TOOL for k in w); kw = dict(LAYERS['clip' if tool and layer in ('world', 'detail') else layer])
        node = vmesh.mesh_node(vmesh.polymesh_open(v, f, [w[k][0] for k in m], scale=[w[k][1] for k in m], smooth=smooth, vnormal=vnormal), GROUP, key=self.key(key), attach=attach,
            **kw)
        self._count('mesh/' + layer); self._count('faces/' + layer, len(f)); return node

    def block(self, poly, z0, z1, mat, layer='world', key=None, tag=None, top=None):
        """prism on a footprint, written and registered in one go"""
        self.solid(poly, z0, z1, tag or key, 'world' if layer == 'world' else 'detail' if layer != 'clip' else 'clip')
        return self.mesh(S.prism(poly, z0, z1, mat, top=top), layer, key)

    def ent(self, cls, at, ang=(0, 0, 0), name=None, key=None, copy=False, **kv):
        """point entity with every FGD default and your keys (a wrong key stops the run). copy=True takes the template's own entity of that class as the base (light, fog, post, probes)"""
        at = tuple(round(float(c), 3) for c in at); ang = tuple(round(float(c), 3) for c in ang); kv = {k: str(v) for k, v in kv.items()}
        if name:
            assert name not in self.names, 'name used twice: ' + name
            self.names[name] = cls; kv['targetname'] = name
        key = self.key('ent/' + (key or name or cls))
        if copy: e = G.clone(self.map, cls, at, ang, group=GROUP, key=key, **kv)
        else: e = P.entity(cls, at, ang, group=GROUP, strict=True, **kv); vmaplib.set_key(e, key, GROUP)
        self._count('ent/' + cls); return e

    def brush(self, cls, shapes, mat='trigger', name=None, key=None, at=None, copy=False, **kv):
        """brush entity: shapes = a shape or a list of closed shapes in world coordinates (their materials are replaced by `mat` unless mat is None)"""
        shapes = [shapes] if isinstance(shapes, tuple) else list(shapes); a = np.array([q for s in shapes for q in s[0]], float)
        at = tuple((a.min(0) + a.max(0)) / 2) if at is None else at; e = self.ent(cls, at, (0, 0, 0), name, key, copy, **kv); key = key or name or cls
        e.attr('children')[2] = []; self._count('mesh/brush', len(shapes))
        for i, (v, f, m) in enumerate(shapes):
            p = P.check((v, f, m)); assert not p, '%s: %s' % (key, p[:1]); m = m if mat is None else [mat] * len(f); w = {k: self.mat(k) for k in sorted(set(m))}
            n = vmesh.mesh_node(vmesh.polymesh_open([tuple(round(float(c), 5) for c in q) for q in v], f, [w[k][0] for k in m], scale=[w[k][1] for k in m]), GROUP, attach=False,
                bake=False, shadows=False, key=self.key('ent/%s/mesh%d' % (key, i)))
            e.attr('children')[2].append(n)
        return e

    def prop(self, model, at, yaw=0.0, scale=1.0, key=None, solid='6', bake=False, tilt=(0.0, 0.0), **kv):
        """prop_static (keys as in monsoon's make_map.py); lightmapped only when asked: props take the light of the probes. model = a role or a path"""
        model = self.model(model) if model in MODELS else model; assert model in self.pak or self.own, 'no such model: ' + model
        e = self.ent('prop_static', at, (tilt[0], yaw, tilt[1]), None, key or 'prop/' + model.split('/')[-1][:-5], model=model, solid=solid, bakelighting='1' if bake else '0', skin='default',
            **kv)
        self.__dict__.setdefault('prop_keys', set()).add(key or '')                                     # for the checks: a boulder has no mesh of its own
        if scale != 1.0: e.attr('scales')[2] = (scale,) * 3 if np.isscalar(scale) else tuple(scale)
        return e

    def dyn(self, name, role, at, ang=(0, 0, 0), solid='0', cls='prop_dynamic', **kv):
        """named prop_dynamic for the script (keys as in monsoon's mv_entities.py)"""
        kw = dict(solid=solid, disableshadows='0', rendercolor='255 255 255', skin='default'); kw.update(kv)
        return self.ent(cls, at, ang, name, model=self.model(role) if role in MODELS else role, **kw)

    def fx(self, name, role, at, start='0', **kv):
        if role in FX_BURN: own, role = FX_BURN[role]; kv = dict(kv, effect_name=own if self.own_burn else FX[role])
        return self.ent('info_particle_system', at, (0, 0, 0), name, **{'effect_name': FX_TORCH if role == 'torch' and self.own_torch else FX.get(role) or FX_OWN[role], 'start_active': start, **kv})

    def snd(self, name, event, at):
        return self.ent('point_soundevent', at, (0, 0, 0), name, soundName=event, startOnSpawn='0', toLocalPlayer='0', stopOnNew='0', saveAndRestore='0')

    def note(self, text): self.notes.append(text)

    # ------------------------------------------------ the end
    def finish(self, path=None):
        """write the .vmap and entities.json. Of the template only its settings and nav data block stay (as in lab/map/make_map.py, whose map ran in CS2)"""
        path = path or '%s/%s.vmap' % (self.out, NAME); old = self._old; main = path.endswith('/%s.vmap' % NAME)
        def settle(d):
            if main: import cheap; cheap.apply(self, d)                 # after every builder (extras and breaks too): small props out of the shadow maps; CF_BAKE=1 bakes the plain ones into the world
            import planes                                               # faces of two materials in one plane flicker: the smaller piece moves half a unit out
            n, left = planes.part(d, self.surf if main else None); self._count('planes/pieces moved', n); self.note('%s: %d pieces moved half a unit out of the plane of another material, %d stay' % (os.path.basename(path), n, len(left)))
                                                            # sub-elements get their id from their place: same layout, same file, byte for byte
            fixed = {id(e) for e in vmaplib.keys_used.values()} | old
            for i, e in enumerate(vmaplib.walk(d.root, set())):
                if id(e) not in fixed: e.guid = uuid.uuid5(vmaplib.NODE_NS, '%s/#%d' % (GROUP, i)).bytes
        G.finish(self.map, path, group=GROUP, keep=lambda c: c.type not in ('CMapEntity', 'CMapMesh', 'CMapGroup'),
            extra_refs=(TOOL['nav'], TOOL['lmres'], TOOL['clip'], TOOL['nodraw'], TOOL['sky']),
                 entities_json=re.sub(r'\.vmap$', '_entities.json', path), before_save=settle)
        return path

    def world_json(self, path=None):
        """boxes of everything solid for the script's stand-in engine: {boxes: [{at, size, yaw, z0, z1, tag}]} (format: docs/SCRIPT_PLAN.md section 15)"""
        out = []
        for p, z0, z1, tag, kind in self.solids:
            if kind == 'clip': continue
            c, hl, hw, ax = self.core.obb(np.array(p))
            out.append(dict(at=[round(float(c[0]), 1), round(float(c[1]), 1)], size=[round(2 * float(hl), 1), round(2 * float(hw), 1)],
                yaw=round(math.degrees(math.atan2(ax[1], ax[0])), 2), z0=round(z0, 1), z1=round(z1, 1), tag=tag))
        path = path or self.out + '/world.json'
        with open(path, 'w', encoding='utf8') as f: json.dump(dict(boxes=out), f)
        return path
