"""lab_map.py: the test map mg_cflab, an addon of its own. Never touches mg_coldfront (it only reads that addon's content folder for materials a guest model asks for).

  python tools/lab_map.py [--out F:/CS2Offload/coldfront_partb_20261228/lab] [--bays D:/work/warfare3/look2/glass/lab_bays.json]

Writes <out>/addon (content files: map, script, all models and materials), <out>/compile_<bay>.txt, <out>/lab.json (what stands where) and prints what is left out and why.
Glass bays A to F stand in a row of small rooms. Every other bay comes from the list file: {"name", "from": folder in addon form, "box": [x0, y0, x1, y1], "skip": [patterns], "auto": true}.
A folder with a piece of map (maps/*.vmap) has it set down in the middle of its bay, and only the materials that piece uses are taken along. A bay with a file lab.json in its folder (or "things" in the list) places exactly that: [{"model" | "material" | "particle" | "cls", "at": [x, y, z] from the middle of the bay, "ang", "name", "keys", "scale", "solid"}].
Without one ("auto") every model, world material and particle of the folder is set out in rows. A file whose own files are missing is left out with a line, and so is a bay without files.
Map keys and shapes as in lab/map/make_map.py and tools/gen/ctx.py, whose maps ran in CS2. LAB_SKIP=winter,rider in the environment leaves bays empty (their pictures take most of the compile). AI-generated (Claude) for skink52. Not compiled when written."""
import argparse, json, math, os, re, shutil, struct, sys, uuid
sys.dont_write_bytecode = True; os.environ.setdefault('OMP_NUM_THREADS', '2')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping')
sys.path[:0] = [REPO + '/create', REPO + '/tools']
import dmx, vmaplib, vmesh, vmapgen as G, primitives as PR, vpkdir
CS2 = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive'); TEMPLATE = CS2 + '/content/csgo_addons/addon_template/maps/xxx_mapname_xxx.vmap'
LIVE = CS2 + '/content/csgo_addons/mg_coldfront'; NAME = 'mg_cflab'; GROUP = 'cflab'; B = 'F:/CS2Offload/coldfront_partb_20261228'
KEEP = ('.vmdl', '.vmat', '.smd', '.dmx', '.fbx', '.obj', '.png', '.tga', '.jpg', '.psd', '.exr', '.vtex', '.vpcf'); TOP = ('models/', 'materials/', 'particles/'); COMP = ('.vmat', '.vmdl', '.vpcf', '.js')
REF = re.compile(r'"((?:materials|models|particles)/[^"\s]+\.(?:png|tga|jpg|psd|exr|vtex|vmat|vmdl|smd|dmx|fbx|obj|vpcf))"', re.I)
T = 'materials/tools/'; SKY, CLIP = T + 'toolsskybox.vmat', T + 'toolsplayerclip.vmat'
SNOW, PLASTER, INNER = 'materials/cbble/snow/snow_fresh_1.vmat', 'materials/cbble/plaster/cbble_painted_plaster_1.vmat', 'materials/cbble/plaster/cbble_painted_plaster_1c.vmat'
FLOOR, CEIL, GRID = 'materials/wood/planks/wood_planks_clean_01.vmat', 'materials/concrete/hr_c/hr_concrete_floor_001.vmat', 'materials/dev/gray_grid_8.vmat'
GLASS = ('materials/glass/hr_g/hr_glass_001.vmat', 'materials/glass/hr_glass_001.vmat', 'materials/glass/glass_generic_shatter.vmat')
UNITS = {SNOW: 256, PLASTER: 256, INNER: 256, FLOOR: 128, CEIL: 256, GRID: 320}
M = 'models/cf/glass/'; EX = 'workshop/content_examples/breakable_glass/breakable_glass_01.vmdl'
W48, W60 = (48, 48, 44), (48, 60, 36)                       # holes of the houses: width, height, sill
ROW = [('A1', 'Valve example 40x76', (44, 80, 24), dict(ctl=EX)), ('A2', 'cobblestone 34x36', (38, 40, 44), dict(ctl='models/de_cbble/cbble_window_wood_05/cbble_window_wood_breakable_34_by_36.vmdl')),
       ('A3', 'anubis 42x80', (46, 84, 20), dict(ctl='models/de_anubis/windows/anubis_window_42x80.vmdl')), ('B1', 'ours 44x44 a', W48, dict(pane='44x44_a', rim=1)),
       ('B2', 'ours 44x56 a, climb', W60, dict(pane='44x56_a', rim=1)), ('B3', 'way two: loose gibs', W48, dict(ctl=M + 'cf_pane_44x44_gib.vmdl', rim=2)), ('C', 'func_breakable', W48, dict(brk=1)),
       ('D', 'cracked', W60, dict(pane='44x56_x', rim=2)), ('E1', 'wiped spot', W48, dict(pane='44x44_c', rim=2)), ('E2', 'swept from a corner', W60, dict(pane='44x56_b', rim=2)),
       ('E3', 'broken before', W48, dict(rim=1)), ('E4', 'boarded', W60, dict(rim=2, boards=1))]
STEP, DEEP, HIGH, WALL = 176.0, 224.0, 136.0, 12.0


def say(*a): print(*a, flush=True)


def tex(path): return UNITS.get(path, 256.0) / float(vmesh.tex_size(path)[0])


def text(p):
    with open(p, encoding='utf8', errors='replace') as f: return f.read()


def png_size(p):
    with open(p, 'rb') as f: h = f.read(24)
    return struct.unpack('>II', h[16:24]) if h[:4] == b'\x89PNG' else (1024, 1024)


class Stage:
    """the addon's content files: whole things only"""
    def __init__(self, out):
        self.out = out; self.src = {}; self.by = {}; self.lost = {}; self.units = {}
        self.pak = {p[:-2] for k in ('csgo', 'core') for p in vpkdir.read_dir('%s/game/%s/pak01_dir.vpk' % (CS2, k)) if p.endswith('_c')}

    def offer(self, bay, folder, skip=()):
        """all files of a folder in addon form; two folders that bring the same name: the first keeps it"""
        n = []
        for d, _, F in os.walk(folder):
            for f in sorted(F):
                q = os.path.relpath(os.path.join(d, f), folder).replace('\\', '/')
                if not (q.startswith(TOP) and f.lower().endswith(KEEP) or q.startswith('maps/scripts/') and q.endswith('.js')) or any(re.search(s, q) for s in skip): continue
                if q in self.src: say('  %s: %s is already there from %s' % (bay, q, self.by[q])); continue
                self.src[q] = os.path.join(d, f).replace('\\', '/'); self.by[q] = bay; n.append(q)
        return n

    def whole(self, q, way=()):
        """True when q and all it names is here, in the game, or (then it is fetched) in the content of mg_coldfront"""
        if q in self.pak or q in way or q.startswith('materials/default/'): return True          # those are in the tools' core content
        if q in self.lost: return False
        if q not in self.src:
            if q.endswith('/piece.vmdl') and q[:-11] + '.vmdl' in self.src: return True          # the compiler makes it out of its pane
            if not os.path.exists(LIVE + '/' + q): self.lost[q] = 'is nowhere'; return False
            self.src[q] = LIVE + '/' + q; self.by[q] = 'mg_coldfront'
        if q.lower().endswith(('.vmat', '.vmdl', '.vpcf', '.vtex')):
            try: t = text(self.src[q])
            except OSError as e: self.lost[q] = str(e); return False
            for r in sorted(set(REF.findall(t))):
                if not self.whole(r, (*way, q)): self.lost[q] = 'names %s, which %s' % (r, self.lost[r] if self.lost[r][:5] != 'names' else 'is not whole'); return False
        return True

    def write(self, only=None):
        """copy what is whole and new; returns {bay: [files to compile]}. only = {bay: the materials its map piece uses}: the rest of that bay's materials stays away"""
        n = 0; need = set(); todo = [q for q in sorted(self.src) if q.endswith(COMP) and not (q.endswith('.vmat') and q not in (only or {}).get(self.by[q], (q,)))]
        def take(q):
            if q in need or q not in self.src: return
            need.add(q)
            if q.lower().endswith(('.vmat', '.vmdl', '.vpcf', '.vtex')):
                for r in REF.findall(text(self.src[q])): take(r)
        for q in todo:
            if self.whole(q): take(q)
            else: say('  left out: %s %s' % (q, self.lost[q]))
        go = {}
        for q in sorted(need):
            if q.endswith(COMP): go.setdefault(self.by[q], []).append(q)
        have = {os.path.relpath(os.path.join(d, f), self.out).replace('\\', '/') for t in (*TOP, 'maps/scripts/') for d, _, F in os.walk(self.out + '/' + t) for f in F}
        for q in have - need: os.remove(self.out + '/' + q)
        for q in need:
            p = self.out + '/' + q; s = os.stat(self.src[q])
            if os.path.exists(p) and os.path.getsize(p) == s.st_size and abs(os.path.getmtime(p) - s.st_mtime) < 1: continue
            os.makedirs(os.path.dirname(p), exist_ok=True); shutil.copy2(self.src[q], p); n += 1
        say('stage: %d files, %d new or changed' % (len(need), n)); return go

    def bounds(self, q):
        """(mins, maxs) of a model from its mesh files, or None. An SMD is turned: x = -y_smd, y = x_smd"""
        lo, hi = [9e9] * 3, [-9e9] * 3
        for f in re.findall(r'filename = "([^"]+\.smd)"', text(self.src[q]), re.I)[:3]:
            if f not in self.src: continue
            on = 0
            with open(self.src[f], errors='replace') as h:
                for l in h:
                    if l.startswith('triangles'): on = 1; continue
                    w = l.split() if on else ()
                    if len(w) < 9: continue
                    try: v = (-float(w[2]), float(w[1]), float(w[3]))
                    except ValueError: continue
                    lo = [min(a, b) for a, b in zip(lo, v)]; hi = [max(a, b) for a, b in zip(hi, v)]
        return (lo, hi) if hi[0] > -9e9 else None


class Lab:
    def __init__(self, out):
        self.d = G.open_map(TEMPLATE, out + '/work'); vmaplib.rng.seed(1337); self.old = {id(e) for e in vmaplib.walk(self.d.root, set())}; self.n = {}; self.log = []
        vmesh.TEX_SIZE.update({SKY: (128, 128), CLIP: (64, 64), GRID: (512, 512)})

    def key(self, k): n = self.n[k] = self.n.get(k, 0) + 1; return k if n == 1 else '%s#%d' % (k, n)

    def block(self, a, b, mat, key, scale=None, bake=True):
        v, f, m = PR.box(a, b, mat); return vmesh.mesh_node(vmesh.polymesh_open(v, f, m, scale=[scale or tex(q) for q in m]), GROUP, bake=bake, shadows=bake, key=self.key(key))

    def ent(self, cls, at, ang=(0, 0, 0), name=None, key=None, copy=False, scale=1.0, **kv):
        kv = {k: str(v) for k, v in kv.items()}
        if name: kv['targetname'] = name
        key = self.key('ent/' + (key or name or cls)); at = tuple(round(float(c), 3) for c in at); ang = tuple(round(float(c), 3) for c in ang)
        if copy: e = G.clone(self.d, cls, at, ang, group=GROUP, key=key, **kv)
        else: e = PR.entity(cls, at, ang, group=GROUP, strict=True, **kv); vmaplib.set_key(e, key, GROUP)
        if scale != 1.0: e.attr('scales')[2] = (float(scale),) * 3
        self.log.append(dict(cls=cls, name=name, at=at, ang=ang, model=kv.get('model'))); return e

    def pane(self, model, at, yaw, name):                          # keys: glass_report.md section 2, copied from stock maps (de_inferno 13103:3:34367)
        return self.ent('prop_dynamic', at, (0, yaw, 0), name, model=model, solid='6', spawnflags='0', disableshadows='3', skin='default', rendercolor='255 255 255', PerformanceMode='PM_NORMAL', BreakableContentsType='BC_DEFAULT')

    def prop(self, model, at, yaw=0.0, solid='0', ang=None, scale=1.0):
        return self.ent('prop_static', at, ang or (0, yaw, 0), key='prop/' + model.split('/')[-1], model=model, solid=solid, bakelighting='0', skin='default', scale=scale)

    def sign(self, text, at, face=0.0, size=0.16):                 # pitch 0, yaw = face + 90, roll 90: lab/map/make_map.py board_angles
        return self.ent('point_worldtext', at, (0, (face + 90) % 360, 90), key='sign', message=text, enabled='1', fullbright='1', color='40 50 70 255', font_size='60', world_units_per_pixel=size, justify_horizontal='1', justify_vertical='1',
            reorient_mode='0')

    def lamp(self, at, color, lumens, reach=700):                  # keys: tools/gen/play.py, the lobbies' lights
        return self.ent('light_omni2', at, (90, 0, 0), key='lamp', brightness_units='1', brightness_lumens=lumens, brightness='2', color=color, range=reach, directlight='1', castshadows='1', colormode='0', enabled='1', bouncescale='1.0', shape='0')


def rooms(L, S, ok, grid):
    """bays A to E: a wall in the plane x = 0 that looks to +x, a room of its own behind each hole; odd ones warm, even ones dark. F: the grid"""
    n = len(ROW); y0 = -n * STEP / 2; panes = 0
    L.block((-DEEP - WALL, y0 - WALL, HIGH), (0, -y0 + WALL, HIGH + 10), CEIL, 'glass/roof'); L.block((-DEEP, y0, 0), (-WALL, -y0, 1), FLOOR, 'glass/floor')
    for i in range(n + 1): y = y0 + i * STEP; L.block((-DEEP, y - 4, 1), (-WALL, y + 4, HIGH), INNER, 'glass/side%d' % i)
    for i, (bay, name, (w, h, sill), q) in enumerate(ROW):
        a, b = y0 + i * STEP, y0 + (i + 1) * STEP; y = (a + b) / 2; zc = sill + h / 2; at = (-5.0, y, zc); hole = '%dx%d' % (w, h)
        for k, (p, r) in enumerate((((-WALL, a, 0), (0, b, sill)), ((-WALL, a, sill + h), (0, b, HIGH)), ((-WALL, a, sill), (0, y - w / 2, sill + h)), ((-WALL, y + w / 2, sill), (0, b, sill + h)))): L.block(p, r, PLASTER, 'glass/%s/wall%d' % (bay, k))
        for k, (p, r) in enumerate((((-DEEP - WALL, a, 0), (-DEEP, y - 32, HIGH)), ((-DEEP - WALL, y + 32, 0), (-DEEP, b, HIGH)), ((-DEEP - WALL, y - 32, 108), (-DEEP, y + 32, HIGH)))): L.block(p, r, INNER, 'glass/%s/back%d' % (bay, k))
        L.block((-DEEP + 6, a + 12, 1), (-DEEP + 40, a + 48, 44), FLOOR, 'glass/%s/box' % bay)
        if i % 2 == 0: L.lamp((-110, y, HIGH - 26), '255 196 128', 1700, 420)
        L.sign('%s  %s' % (bay, name), (4, y, HIGH - 6), 0, .14)
        if 'ctl' in q:
            if ok(q['ctl']): L.pane(q['ctl'], at, 0, 'lab_ctl_' + bay)
            else: say('  bay %s without its pane: %s %s' % (bay, q['ctl'], S.lost.get(q['ctl'], '')))
        if 'pane' in q and ok(M + 'cf_pane_%s.vmdl' % q['pane']): panes += 1; L.pane(M + 'cf_pane_%s.vmdl' % q['pane'], at, 0, 'cf_pane_%02d' % panes)
        for m in ['cf_wframe_%s_m' % hole, 'cf_wrim_%s_%d' % (hole, q.get('rim', 0))] * ('rim' in q) + ['cf_wboards_%s_%d' % (hole, q.get('boards', 0))] * ('boards' in q):
            if ok(M + m + '.vmdl'): L.prop(M + m + '.vmdl', at)
        if 'brk' in q:                                         # keys: de_nuke 2:61814:21692
            e = PR.brush_entity('func_breakable', PR.box((-5.4, y - w / 2, sill), (-4.6, y + w / 2, sill + h), S.glass), group=GROUP, targetname='lab_brk_C', health='1', material='0', propdata='24', spawnflags='0', disableshadows='1')
            vmaplib.set_key(e, 'ent/brk', GROUP); L.log.append(dict(cls='func_breakable', name='lab_brk_C', at=(-5, y, zc)))
    m = M + 'cf_pane_44x44_a.vmdl'                              # F: as many as the town could have, away from the rest
    if ok(m):
        for k in range(93): L.pane(m, (grid[0], grid[1] + (k % 31 - 15) * 50, 24 + 50 * (k // 31)), 0, 'lab_grid_%02d' % (k + 1))
        L.sign('F  93 panes', (grid[0], grid[1], 186), 0, .3)
    return panes


def bay(L, S, b, ok):
    """a free bay: the list of its lab.json, or everything of its folder in rows"""
    x0, y0, x1, y1 = b['box']; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; name = b['name']; put = 0; L.sign(name.upper(), (x0 + 8, cy, 150), b.get('face', 0), .4)
    things = b.get('things'); f = (b.get('from') or '') + '/lab.json'
    if things is None and os.path.exists(f): things = json.load(open(f, encoding='utf8')); things = things.get('things', things) if isinstance(things, dict) else things

    def tile(q, x, y, z=0.0, w=120.0, stand=False):
        """a slab with a world material"""
        p = [r for r in REF.findall(text(S.src[q])) if r.lower().endswith('.png')] if q in S.src else []; p = [r for r in p if 'col' in r.split('/')[-1]] or p
        if q not in vmesh.TEX_SIZE: vmesh.TEX_SIZE[q] = S.units.get(q, (0, 0))[1] and (S.units[q][1],) * 2 or (png_size(S.src[p[0]]) if p and p[0] in S.src else tuple(vmesh.tex_size(q)))
        UNITS[q] = S.units.get(q, (256, 0))[0]
        if stand: L.block((x - 4, y - w / 2, z), (x + 4, y + w / 2, z + w), q, name + '/slab')
        else: L.block((x - w / 2, y - w / 2, z), (x + w / 2, y + w / 2, z + 3), q, name + '/slab')
    if b.get('piece'):
        f, _, _, lo, hi = b['piece']; at = (round(cx - (lo[0] + hi[0]) / 2), round(cy - (lo[1] + hi[1]) / 2), b.get('lift', 1)); put = graft(b['piece'], at); say('  %s: %s set down at %s, %d nodes' % (name, f, at, put))
    if things is not None:
        for t in things:
            try:
                q = t.get('model') or t.get('material') or t.get('particle'); at = list(t.get('at', [0, 0, 0])) + [0]; at = (cx + at[0], cy + at[1], at[2]); ang = t.get('ang', [0, t.get('yaw', 0), 0]); kv = dict(t.get('keys', {})); s = t.get('scale', 1.0)
                if q and not ok(q): say('  %s: %s left out, %s' % (name, q, S.lost.get(q, 'not here'))); continue
                if t.get('cls'): L.ent(t['cls'], at, ang, t.get('name'), scale=s, **({'model': q} if t.get('model') else {'effect_name': q} if q else {}), **kv)
                elif t.get('model') and t.get('name'): L.ent('prop_dynamic', at, ang, t['name'], scale=s, **{'model': q, 'solid': t.get('solid', '6'), 'skin': 'default', **kv})
                elif t.get('model'): L.prop(q, at, solid=t.get('solid', '6'), ang=ang, scale=s)
                elif t.get('particle'): L.ent('info_particle_system', at, ang, t.get('name'), key='fx', effect_name=q, start_active='1')
                else: tile(q, at[0], at[1], at[2], t.get('size', 120.0), t.get('stand', False))
                put += 1
            except (KeyError, ValueError, TypeError, IndexError) as e: say('  %s: %s left out: %r' % (name, t, e))
    elif b.get('auto', True) and not b.get('piece'):
        mine = [q for q in sorted(S.src) if S.by[q] == name and ok(q)]; used = {r for q in mine if q.endswith('.vmdl') for r in REF.findall(text(S.src[q]))}; x, y, deep = x0 + 40.0, y0 + 40.0, 0.0
        for q in [q for q in mine if q.endswith('.vmdl')] + [q for q in mine if q.endswith('.vmat') and q not in used] + [q for q in mine if q.endswith('.vpcf')]:
            w0 = b.get('tile', 96.0) / 2; box = (S.bounds(q) or ([-80, -80, 0], [80, 80, 160])) if q.endswith('.vmdl') else ([-w0, -w0, 0], [w0, w0, 0]); w, d = box[1][0] - box[0][0], box[1][1] - box[0][1]
            if max(w, d) > 700: say('  %s: %s is %d x %d u, left out' % (name, q, w, d)); continue
            gap = b.get('gap', 24)
            if y + d > y1 - 24: y = y0 + 40.0; x += deep + gap; deep = 0.0
            if x + w > x1 - 24: say('  %s: no room for %s and what follows' % (name, q)); break
            if q.endswith('.vmdl'): L.prop(q, (x - box[0][0], y - box[0][1], max(0.0, -box[0][2])))
            elif q.endswith('.vmat'): tile(q, x + w / 2, y + d / 2, 0.0, w)
            else: L.ent('info_particle_system', (x + w / 2, y + d / 2, 40), key='fx', effect_name=q, start_active='1')
            L.sign(q.split('/')[-1].rsplit('.', 1)[0], (x + w + 6, y + d / 2, 7), 0, .055); y += d + gap; deep = max(deep, w); put += 1
    say('bay %s: %d things' % (name, put)); return put


FLAGS = [('g', 'cf_flag_mast', 1.0, (-1800, 480), 0.0), ('r', 'cf_flag_roof', .55, (-1800, 1040), 16.0)]                       # id, mast, scale, place, height of what it stands on


def flags(L, S, ok):
    """a mast on the ground and one on a roof (here a slab men can step on), each with its loose cloth: keys, places and clips as in marks() of tools/gen/play.py. The script moves the cloths"""
    M = 'models/coldfront/cf_flag/'
    if not all(ok(M + q + '.vmdl') for q in ('cf_flag_mast', 'cf_flag_roof', 'cf_flag_cloth')): say('  flags: mast or cloth not here, the bay stays empty'); return 0
    for i, mast, k, (x, y), z in FLAGS:
        if z: L.block((x - 130, y - 130, 0), (x + 130, y + 130, z), PLASTER, 'flags/roof')
        dyn = dict(disableshadows='0', rendercolor='255 255 255', skin='default')
        L.ent('prop_dynamic', (x, y, z), (0, 0, 0), 'cf_pole_' + i, scale=k, model=M + mast + '.vmdl', solid='6', **dyn)
        L.ent('prop_dynamic', (x, y, z + 243.0 * k), (0, 0, 0), 'cf_flagcloth_' + i, scale=k, model=M + 'cf_flag_cloth.vmdl', solid='0', IdleAnim='fly', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', **dyn)
        if not z:                                                     # the step of the stone, then the block and the mast: eight-sided, as in play.py
            for r, top, w in ((22 * k, 12 * k, 'step'), (14 * k, 525.0 * k, 'clip')):
                v, f, m = PR.prism([(x + r * math.cos(math.pi / 8 + j * math.pi / 4), y + r * math.sin(math.pi / 8 + j * math.pi / 4)) for j in range(8)], 0.0, top, CLIP)
                vmesh.mesh_node(vmesh.polymesh_open(v, f, m, scale=[1.0] * len(m)), GROUP, bake=False, shadows=False, key=L.key('flags/' + w))
        L.sign('%s mast, scale %g' % ('ground' if not z else 'roof', k), (x - 60, y - 140, 60), -90, .16)
    say('bay flags: 2 masts with their cloths'); return 2


def flag_code():
    """the pole part of src/60_conquest.js and its numbers, word for word: the lab tests the map's code, not a copy that can grow apart"""
    t = text(ROOT + '/src/60_conquest.js').replace('\r', ''); out = ['const CONFIG = { FLAGS: { CLOTH: %s } };' % re.search(r'CLOTH: (\{.*?\})', text(ROOT + '/src/02_cfg_game.js')).group(1)]
    for n in ('poleTarget', 'poleCloth', 'clothSkin', 'clothPut', 'tickCloths', 'drawPole'):
        i = t.index('function %s(' % n); e = t.index('\n', i); out.append(t[i:e] if t[e - 1] == '}' else t[i:t.index('\n}\n', i) + 2])
    return '\n'.join(out)


def piece(folder):
    """a builder's own piece of map (<folder>/maps/*.vmap): (its nodes, the materials they use, mins, maxs)"""
    f = sorted(p for p in (os.listdir(folder + '/maps') if os.path.isdir(folder + '/maps') else ()) if p.endswith('.vmap'))
    if not f: return None
    d = dmx.DMX.load('%s/maps/%s' % (folder, f[0])); kids = [c for c in G.world_of(d).get('children') if c.type in ('CMapMesh', 'CMapEntity', 'CMapGroup')]; mats = set(); lo, hi = [9e9] * 3, [-9e9] * 3
    for c in [c for k in kids for c in (k, *G.walk_nodes(k)) if c.type == 'CMapMesh']:
        mats |= set(c.get('meshData').get('materials') or []); o = c.get('origin') or (0, 0, 0)
        for s in c.get('meshData').get('vertexData').get('streams'):
            if s.get('semanticName') == 'position':
                for v in s.get('data'): lo = [min(a, b + e) for a, b, e in zip(lo, v, o)]; hi = [max(a, b + e) for a, b, e in zip(hi, v, o)]
    return f[0], kids, mats, lo, hi


def graft(p, at):
    """the nodes of such a piece, moved to `at`, as new nodes of our map. Every node's origin is in world coordinates, children's too"""
    n = 0
    for k in p[1]:
        for c in (k, *G.walk_nodes(k)):
            a = c.attr('origin')
            if a is not None: a[2] = tuple(float(u + v) for u, v in zip(a[2], at))
            i = c.attr('nodeID')
            if i is not None: i[2] = vmaplib.node_id()
            n += 1
        vmaplib.new_children.append(k)
    return n


def units_of(folder):
    """winter.json beside the files says how many units and pixels a ground picture covers: {"g": {role: [path, units, pixels]}}"""
    p = folder + '/winter.json'; out = {}
    if os.path.exists(p):
        for v in json.load(open(p, encoding='utf8')).values():
            for q in v.values() if isinstance(v, dict) else ():
                if isinstance(q, list) and len(q) == 3 and str(q[0]).endswith('.vmat'): out[q[0]] = (q[1], q[2])
    return out


def script(out, info):
    """the lab's script: tools/lab_script.js with the list of what stands here"""
    t = text(ROOT + '/tools/lab_script.js'); assert t.count('/*LAB*/null') == 1; os.makedirs(out + '/addon/maps/scripts', exist_ok=True)
    with open(out + '/addon/maps/scripts/%s.js' % NAME, 'w', encoding='utf8', newline='\n') as f: f.write(t.replace('/*LAB*/null', json.dumps(info)).replace('/*FLAGCODE*/', flag_code()))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=B + '/lab'); ap.add_argument('--bays', default='D:/work/warfare3/look2/glass/lab_bays.json'); a = ap.parse_args(); O = a.out
    os.makedirs(O + '/addon/maps', exist_ok=True); skip = os.environ.get('LAB_SKIP', '').split(','); bays = [dict(b, **{'from': ''}) if b['name'] in skip else b for b in json.load(open(a.bays, encoding='utf8'))]; S = Stage(O + '/addon'); S.offer('glass', B + '/glass/addon')
    for b in bays:
        f = b.get('from') or ''; n = len(S.offer(b['name'], f, b.get('skip', ()))) if os.path.isdir(f) else 0; S.units.update(units_of(f)); say('%s: %d files in %s' % (b['name'], n, f) if n else '%s: no files in %s, the bay stays empty' % (b['name'], f))
    S.glass = next(p for p in GLASS if p in S.pak); miss = [p for p in (SNOW, PLASTER, INNER, FLOOR, CEIL, GRID) if p not in S.pak]; assert not miss, miss
    for b in bays:
        if b.get('from') and os.path.isdir(b['from']): b['piece'] = piece(b['from'])
    only = {b['name']: b['piece'][2] for b in bays if b.get('piece')}
    for q in sorted(set().union(*only.values())):
        if not S.whole(q): say('  a material of a piece of map is not whole: %s %s' % (q, S.lost.get(q)))
    go = S.write(only); ok = S.whole; L = Lab(O); x0, y0, x1, y1 = -2100, -1500, 1700, 1500
    L.block((x0, y0, -32), (x1, y1, 0), SNOW, 'ground'); L.block((420, -600, 0), (1020, 600, 1), GRID, 'rider')         # 1,200 x 600, one unit high: not in the snow's plane
    for k, (p, q) in enumerate((((x0, y0, 0), (x1, y0 + 16, 72)), ((x0, y1 - 16, 0), (x1, y1, 72)), ((x0, y0 + 16, 0), (x0 + 16, y1 - 16, 72)), ((x1 - 16, y0 + 16, 0), (x1, y1 - 16, 72)))):
        L.block(p, q, PLASTER, 'edge%d' % k); L.block((p[0], p[1], 72), (q[0], q[1], 600), CLIP, 'clip%d' % k, scale=1.0, bake=False)
    G.shell((-2600, -2000, -600, 2200, 2000, 1500), SKY, group=GROUP, key='sky'); panes = rooms(L, S, ok, (1300.0, 0.0)); L.sign('RIDER 1200 x 600', (424, 0, 120), 180, .3)
    for n, (x, y) in dict(a=(420, -600), b=(1020, -600), c=(1020, 600), d=(420, 600), mid=(720, 0)).items(): L.ent('info_target', (x, y, 8), name='rider_' + n, spawnflags='2')
    done = {b['name']: flags(L, S, ok) if b['name'] == 'flags' else bay(L, S, b, ok) for b in bays if b['name'] != 'rider' or os.path.exists((b.get('from') or '') + '/lab.json')}
    # light as on the map: overcast, a low cold sun that falls on the windows
    L.ent('light_environment', (0, 0, 1300), (38, 205, 0), 'lab_sun', copy=True, color='255 236 214', brightness='1.6', castshadows='1', directlight='1', skycolor='196 212 235', skyintensity='1.0', angulardiameter='2.0')
    L.ent('env_sky', (64, 0, 1300), name='sky', copy=True, skyname='materials/skybox/sky_overcast_01.vmat', tint_color='255 255 255', brightnessscale='1.0')
    v = PR.brush_entity('post_processing_volume', PR.box((192, -64, 1200), (320, 64, 1300), T + 'toolstrigger.vmat'), group=GROUP, targetname='lab_post', postprocessing='lighting/postprocessing/basepostprocess_filmic.vpost', master='1',
        minexposure='0.6', maxexposure='1.6', enableexposure='1', fadetime='0.4', exposurespeedup='3.0', exposurespeeddown='2.0', spawnflags='4097'); vmaplib.set_key(v, 'ent/post', GROUP)

    def probe(key, b, vox, level):
        c = [(b[k] + b[k + 3]) / 2 for k in range(3)]; g = lambda i: '%g %g %g' % tuple(b[k + i] - c[k] for k in range(3))
        L.ent('env_combined_light_probe_volume', c, key='probe/' + key, copy=True, box_mins=g(0), box_maxs=g(3), voxel_size='%.1f' % vox, indoor_outdoor_level=level, flood_fill='1', bakefarz='4096', edge_fade_dists='0 32 0')
    probe('yard', (x0, y0, -20, x1, y1, 420), 72, 0)
    for i in range(len(ROW)): y = -len(ROW) * STEP / 2 + i * STEP; probe('room%d' % i, (-DEEP, y + 4, 2, -WALL, y + STEP - 4, HIGH), 24, 1)
    vmaplib.set_key(G.lmres_box((x0, y0, -8, x1, y1, 200), GROUP), 'lmres', GROUP)
    for k, x in (('yard', 200), ('west', -1140)): G.nav_seed((x, -24, 2, x + 48, 24, 34), GROUP, key='nav/' + k)
    for k in range(32): L.ent('info_player_terrorist' if k % 2 else 'info_player_counterterrorist', (330, -720 + 46 * k, 8), (0, 180, 0), key='start', enabled='1', priority='0')
    L.ent('info_map_parameters', (0, 0, 500), name='map_params', buying='0', usenormalspawnsfordm='1', disableautogenerateddmspawns='1'); L.ent('point_script', (0, 0, 520), name='lab', cs_script='maps/scripts/%s.vjs' % NAME)
    info = dict(panes=[[e['name'], *map(float, e['at'])] for e in L.log if e['name'] and e['name'].startswith(('cf_pane_', 'lab_ctl_', 'lab_brk_', 'lab_grid_'))], bays=done); script(O, info)

    def settle(d):                                                       # same data, same file, byte for byte (lab/map/make_map.py)
        fixed = {id(e) for e in vmaplib.keys_used.values()} | L.old
        for i, e in enumerate(vmaplib.walk(d.root, set())):
            if id(e) not in fixed: e.guid = uuid.uuid5(vmaplib.NODE_NS, '%s/#%d' % (GROUP, i)).bytes
    G.finish(L.d, O + '/addon/maps/%s.vmap' % NAME, group=GROUP, keep=lambda c: c.type not in ('CMapEntity', 'CMapMesh', 'CMapGroup'), extra_refs=(G.NAVATTR, G.LMRES, SKY, CLIP), entities_json=O + '/entities.json', before_save=settle)
    for f in os.listdir(O):
        if f.startswith('compile_'): os.remove(O + '/' + f)
    rank = {'.vmat': 1, '.vmdl': 2, '.vpcf': 3, '.js': 4}
    for k, q in go.items():
        q.sort(key=lambda p: (rank[os.path.splitext(p)[1]], p))
        with open('%s/compile_%s.txt' % (O, k), 'w', newline='\n') as f: f.write('\n'.join(q) + '\n')
    json.dump(dict(info, things=L.log, compile={k: len(v) for k, v in go.items()}), open(O + '/lab.json', 'w'), indent=0); total = sum(map(len, go.values()))
    say('mg_cflab: %d panes of ours in the row, %d with the grid and the controls; %d files to compile (%s); %d files left out' % (panes, len(info['panes']), total, ', '.join('%s %d' % (k, len(v)) for k, v in sorted(go.items())), len([q for q in S.lost if q in S.src])))


if __name__ == '__main__': main()
