"""own_addon.py: puts all our own models, materials and textures of mg_coldfront into one folder in addon form, checks them, and writes the compile list.

  python tools/own_addon.py                          collect everything there is into <stage>/own_addon, check it, write own_compile_list.txt and own_addon.json
  ... --check                                        only check what is staged
  ... --skip tank_w,soldiers                         leave sources out        --only gunships,aa   take these alone (the rest of the stage goes)
  ... --add ui=D:/work/warfare3/own/ui/out           one more folder in addon form
  ... --gen D:/work/warfare3/gen/v8/out              also check the models and materials named by the map (entities and meshes: run.json) and by the staged script

A source that does not exist is left out and said. The stage holds content files only (vmdl, vmat, smd, dmx, png ...), nothing is written into CS2.
Errors (exit 1): a file two sources bring with different content, a name in a .vmdl, .vmat, entity or script that is neither here nor in the game, one that is here AND in
the game (ours would hide Valve's), a skin that does not remap from the default material, a mesh or body group that is not in its model, parts.json of the build not the
one of the project. Checked offline: whether resourcecompiler takes the files is not known here. AI-generated (Claude) for skink52."""
import argparse, filecmp, json, math, os, re, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping')
WORK = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3'); STAGE = WORK + '/stage'; OUT = STAGE + '/own_addon'
CS2 = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive')
# name: (folder, form[, folder whose builds win: a model that is also there is taken from there]). addon = the folder is an addon; addons = each folder in it is one; gunship = flat folders whose files name themselves models/cf/gunship/<folder>/
SOURCES = {'houses': (WORK + '/own/houses/out', 'addon'), 'gunships': (WORK + '/own/gunships/src/out', 'gunship'), 'aa': (WORK + '/own/aa/src/out', 'addons', ROOT + '/models/aa/out'), 'tubes': (ROOT + '/models/aa/out', 'addons'),      # tubes and rounds: the build whose picture layout the hand-held launchers use
           'tank_w': (WORK + '/models/tanks/out/cf_tank_w', 'addon'), 'tank_e': (WORK + '/models/tanks/out/cf_tank_e', 'addon'),      # the builds models/tanks/README.md names
           'uniforms': (WORK + '/uniforms/ship/addon', 'addon'),                            # the shop's uniforms (docs/SOLDIERS.md), the fixed copy ship.py makes: models/player/gmod/cfw* and cfe*
           'soldiers': (WORK + '/soldiers/addon', 'addon'), 'launchers': (WORK + '/models/aa_hand/addon', 'addon'),
           'torch': (WORK + '/repair/addon', 'addon'),                                       # the SUPPORT class's blowtorch: models/torch/build_torch.py writes it
           'guns': (WORK + '/own/guns/out', 'addon'),                                        # our own guns, skins and the last word on weapons.vdata: models/guns/cf_guns.py writes them
           'ember': (WORK + '/own/ember/out', 'addon'),                                     # the coals in the bakery's oven: tools/gen/ember.py paints them
           'notices': (WORK + '/own/notices/out', 'addon'),                                 # menu, calendar, notices on the walls inside: tools/gen/notices.py paints them
           'glass': ('F:/CS2Offload/coldfront_partb_20261228/glass/addon', 'addon'),       # frosted breakable panes, their frames and ice teeth: models/glass/build.py writes them
           'winter': ('F:/CS2Offload/coldfront_partb_20261228/winter/addon', 'addon'),     # snow: tools/gen/winter_mats.py writes it
           'inside': ('F:/CS2Offload/coldfront_partb_20261228/inside/addon', 'addon'),     # furniture: tools/make_props_in.py writes it
           'outside': ('F:/CS2Offload/coldfront_partb_20261228/outside/addon', 'addon'),   # carts, stacks, booths, walls' tops: tools/make_props.py writes them
           'front': ('F:/CS2Offload/coldfront_work_20261228/front/addon', 'addon'),        # what hangs on the house fronts and lies under the outside stairs: tools/gen/town_front.py writes it
           'green': ('F:/CS2Offload/coldfront_extras_20261229/green/addon', 'addon'),          # hedges, shrubs, reeds, ivy: tools/make_green.py writes them
           'rail': ('F:/CS2Offload/coldfront_extras_20261229/rail/addon', 'addon'),            # the coach's missing ends, signal bridge, salt conveyor: tools/make_rail.py writes them
           'shops': ('F:/CS2Offload/coldfront_extras_20261229/shops/addon', 'addon'),          # signs, shop windows, posters: tools/make_shops.py writes them
           'litter': ('F:/CS2Offload/coldfront_extras_20261229/litter/addon', 'addon'),        # rubbish and marks on the ground and walls: tools/make_litter.py writes them
           'yard': ('F:/CS2Offload/coldfront_extras_20261229/yard/addon', 'addon'),            # playground, gardens, bus stop: tools/make_yard.py writes them
           'advent': ('F:/CS2Offload/coldfront_extras_20261229/advent/addon', 'addon'),        # the market in December: tools/make_advent.py writes it
           'banks': ('F:/CS2Offload/coldfront_extras_20261229/banks/addon', 'addon'),          # hedge and grass of the field banks: tools/make_banks.py writes them
           'breaks': ('F:/CS2Offload/coldfront_extras_20261229/breaks/addon', 'addon'),        # walls and props that break: tools/make_breaks.py writes them
           'wallart': ('F:/CS2Offload/coldfront_extras_20261229/wallart/addon', 'addon'),      # paint on the border wall: tools/make_wallart.py writes it
           'feet': ('F:/CS2Offload/coldfront_extras_20261229/feet/addon', 'addon'),            # drifts, grass, dressing at the foot of walls: tools/make_feet.py writes them
           'wheel': ('F:/CS2Offload/coldfront_extras_20261229/wheel/addon', 'addon'),          # the mill wheel's two materials at Valve's paths: tools/make_wheel.py writes them
           'small': ('F:/CS2Offload/coldfront_work_20261228/fix_play/small/addon', 'addon'),  # tracer, tank shell, mine, ammunition crate: models/small/build.py writes them
           'bikes': (WORK + '/models/bikes/out/addon', 'addon'),                           # the two motorbikes: models/bikes/build.py writes them
           'rider': (WORK + '/models/bikes/rider/addon', 'addon'),                         # the riders' invisible carrier and the box that stops bullets: models/bikes/rider/pack.py writes them
           'flags': (WORK + '/own/flags/out', 'addon'),                                     # masts and waving cloths of the five flags: tools/flag_models.py writes them
           'fx': (WORK + '/fx/final', 'addon'),                                              # the tank gun's particles: fx/final/tank_fx.py writes them
           'burn': (WORK + '/fx/burn', 'addon'),                                             # smoke, fire and explosion of a hit tank: models/tanks/burn_fx.py writes them
           'kits': (os.environ.get('CF_KITS', 'F:/CS2Offload/coldfront_r2_20270101/kits/ready'), 'addons'),      # round 2: one folder a kit (street, farm, rail ...), built by tools/gen/swap2.py build, put in the place of the old things by tools/gen/swap2.py
           'ground': (WORK + '/own/ground/out', 'addon'), 'ui': (WORK + '/own/ui/addon', 'addon')}
# the deliveries of January 2027 (tools/gen/ground_new.py), only with their switches: ground pictures of models/ground/g2_build.py, bank material and bridge pieces of models/bridge/build.py
for _n, _k, _d in (('ground2', ('COLDFRONT_GROUND2',), os.environ.get('COLDFRONT_GROUND2_OUT', ROOT + '/models/ground/out/addon')), ('bridge2', ('COLDFRONT_BANKS2', 'COLDFRONT_BRIDGE2'), os.environ.get('COLDFRONT_BRIDGE2_OUT', ROOT + '/models/bridge/out/addon'))):
    if any(os.environ.get(k) == '1' for k in _k) and os.path.isdir(_d): SOURCES[_n] = (_d, 'addon')
# a file several sources write on purpose, one on top of the other: the later one of the list holds the others' text too. Its own blocks (weapons) apart, both must say the same
LATER = {'scripts/weapons.vdata': [('torch', ['weapon_taser']), ('guns', ['weapon_' + c for c in 'galilar mp5sd ak47 m4a1 m249 negev ssg08 awp hkp2000 glock'.split()])]}
BUILT = {'gunships': WORK + '/own/gunships/src/parts.json', 'aa': WORK + '/own/aa/src/parts.json', 'tanks': WORK + '/models/tanks/out/parts.json'}
KEEP = ('.vmdl', '.vmat', '.smd', '.dmx', '.fbx', '.obj', '.png', '.tga', '.jpg', '.psd', '.exr', '.tif', '.vtex', '.vdata', '.vpcf', '.vsndevts', '.wav', '.mp3', '.vsurf', '.svg')
IMAGE = ('.png', '.tga', '.jpg', '.psd', '.exr', '.tif', '.vtex'); TOP = ('models/', 'materials/', 'scripts/', 'particles/', 'sounds/', 'soundevents/', 'panorama/')
ORDER = ('.vtex', '.vmat', '.vmdl', '.vpcf', '.vdata', '.vsndevts')                      # what resourcecompiler is given; pictures and meshes go in with the file that names them


def parts(kind):
    """models/<kind>/parts.json of the project: {model name: ...}. tanks, gunships or aa; {} when there is none"""
    p = '%s/models/%s/parts.json' % (ROOT, kind)
    return models_of(p) if os.path.exists(p) else {}


def rack_at(rack, layout):
    """where our rack stands: at its place in the layout, or slid along its own length just far enough that no man spawns inside it (it is longer than the stand-in).
    The map (tools/gen/play.py) and the script's data (tools/export_layout.py) both ask here"""
    lo, hi = parts('aa')['cf_rack']['parts']['rack']['bounds']; a = math.radians(rack.get('yaw', 0)); c, s = math.cos(a), math.sin(a); x, y = rack['at'][:2]; half = 17 * (abs(c) + abs(s))      # a man 32 u wide and 1 u of air
    for sx, sy in [q[:2] for b in layout['bases'].values() for q in b['spawns']] + [q['at'][:2] for f in layout['flags'] for q in f['spawns']]:
        f, l = (sx - x) * c + (sy - y) * s, -(sx - x) * s + (sy - y) * c; need = (hi[1] if l > 0 else -lo[1]) + half - abs(l)
        if need > 0 and lo[0] - half < f < hi[0] + half: d = math.copysign(math.ceil(need), -l); x, y = x - d * s, y + d * c
    return [round(x, 1), round(y, 1)]


def models_of(p):
    d = json.load(open(p, encoding='utf8')); return {k: v for k, v in d.get('models', d).items() if isinstance(v, dict) and k[0] != '_'}


def built(src=None):
    """every content file our sources hold now, staged or not: small letters"""
    return {q.lower() for n, (d, *form) in (src or SOURCES).items() if os.path.isdir(d) for q, _ in listing(n, d, *form)[0]}


def staged(root=OUT):
    """set of the files of the stage, in small letters, or an empty set"""
    return {os.path.relpath(os.path.join(d, f), root).replace('\\', '/').lower() for d, _, F in os.walk(root) for f in F}


# ---------------------------------------------------------------- collecting
def listing(name, folder, form, newer=''):
    """[(path in the addon, file)] of one source, and what was left out"""
    out, left = [], []
    roots = [(folder, '')] if form == 'addon' else [('%s/%s' % (folder, n), 'models/cf/gunship/%s/' % n if form == 'gunship' else '') for n in sorted(os.listdir(folder))
                                                    if os.path.isdir('%s/%s' % (folder, n)) and not n.startswith(('_', '.')) and not (newer and os.path.isdir('%s/%s' % (newer, n)))]
    for r, pre in roots:
        for d, _, F in os.walk(r):
            for f in sorted(F):
                q = pre + os.path.relpath(os.path.join(d, f), r).replace('\\', '/')
                (out if f.lower().endswith(KEEP) and q.startswith(TOP) else left).append((q, os.path.join(d, f).replace('\\', '/')))
    return out, [q for q, _ in left]


def without(path, blocks):
    """the lines of a vdata file without these weapons' blocks"""
    L = open(path, encoding='utf8').read().splitlines()
    for block in blocks:
        a = next((i for i, x in enumerate(L) if x.startswith('\t%s = ' % block)), None)
        if a is not None: b = next(i for i in range(a + 1, len(L)) if L[i].rstrip(',') == '\t}'); L = L[:a] + L[b + 1:]
    return L


def collect(src, out, say=print):
    """copies what changed, takes away what no source has any more. Returns (errors, {source: numbers})"""
    want, bad, info = {}, [], {}
    for name, (folder, *form) in src.items():
        if not os.path.isdir(folder): info[name] = None; say('%-10s not there: %s' % (name, folder)); continue
        L, left = listing(name, folder, *form); info[name] = dict(folder=folder, files=len(L), mb=round(sum(os.path.getsize(f) for _, f in L) / 1e6, 1), vmdl=sum(q.endswith('.vmdl') for q, _ in L),
                                                                 vmat=sum(q.endswith('.vmat') for q, _ in L), left_out=len(left))
        say('%-10s %5d files %7.1f MB  %4d vmdl %4d vmat%s' % (name, len(L), info[name]['mb'], info[name]['vmdl'], info[name]['vmat'], '  (%d other files left out)' % len(left) if left else ''))
        for q, f in L:
            k = q.lower()
            if k not in want: want[k] = (q, f, name); continue
            q0, f0, n0 = want[k]; chain = [c for c in LATER.get(k, []) if c[0] in (name, n0)]
            if q == q0 and chain:
                first, blocks = chain[-1]; blocks = sum((b for _, b in LATER[k][:[c[0] for c in LATER[k]].index(first) + 1]), []) if len(chain) < 2 else blocks      # against a source below the list (launchers): all blocks up to his
                if without(f, blocks) != without(f0, blocks): bad.append('%s of %s and of %s differ in more than %s: build %s again' % (q, n0, name, ', '.join(blocks), first))
                if first == name: want[k] = (q, f, name)
                continue
            if q != q0: bad.append('%s (%s) and %s (%s) differ only in capitals' % (q0, n0, q, name))
            elif not filecmp.cmp(f, f0, shallow=False): bad.append('%s comes from %s and from %s, not the same file' % (q, n0, name))
    if os.path.isdir(out):
        for d, _, F in os.walk(out, topdown=False):
            for f in F:
                q = want.get(os.path.relpath(os.path.join(d, f), out).replace('\\', '/').lower())
                if not q or q[0].split('/')[-1] != f: os.remove(os.path.join(d, f))         # gone, or its capitals changed: Windows would keep the old spelling
            if d != out and not os.listdir(d): os.rmdir(d)
    n = 0
    for q, f, _ in want.values():
        t = '%s/%s' % (out, q); s = os.stat(f)
        if os.path.exists(t) and os.path.getsize(t) == s.st_size and abs(os.path.getmtime(t) - s.st_mtime) < 0.01: continue
        os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy2(f, t); n += 1
    say('stage: %d files, %d copied now' % (len(want), n)); return bad, info


# ---------------------------------------------------------------- reading
TOK = re.compile(r'\s+|//[^\n]*|<!--.*?-->|("""\n?.*?"""|"(?:\\.|[^"\\])*"|[{}\[\]=,:]|[^\s{}\[\]=,:"]+)', re.S)


def kv3(text):
    """a KV3 text file as dicts and lists"""
    T = [m[1] for m in TOK.finditer(text) if m[1]]; i = 0
    def val():
        nonlocal i
        t = T[i]; i += 1
        if t == '{':
            d = {}
            while T[i] != '}':
                k = T[i].strip('"'); i += 1
                if T[i] != '=': raise ValueError('no = after ' + k)
                i += 1; d[k] = val()
                if T[i] == ',': i += 1
            i += 1; return d
        if t == '[':
            a = []
            while T[i] != ']':
                a.append(val())
                if T[i] == ',': i += 1
            i += 1; return a
        if i < len(T) and T[i] == ':': i += 1; return val()                                 # resource:"..."
        return t.strip('"') if t[0] == '"' else {'true': True, 'false': False, 'null': None}.get(t, t)
    return val()


def nodes(d, cls):
    if isinstance(d, dict):
        if d.get('_class') == cls: yield d
        for v in d.values(): yield from nodes(v, cls)
    elif isinstance(d, list):
        for v in d: yield from nodes(v, cls)


def model(path):
    """what a .vmdl says about itself: files, meshes, remaps, skins, body groups"""
    d = kv3(open(path, encoding='utf8').read()); r = d['rootNode']; m = lambda n: {q['from']: q['to'] for q in n.get('remaps', [])}
    D = list(nodes(r, 'DefaultMaterialGroup')); G = list(nodes(r, 'MaterialGroup')); names = lambda q: q if isinstance(q, str) else q.get('mesh_name') or q.get('name')
    return dict(files=[n['filename'] for c in ('RenderMeshFile', 'PhysicsHullFile', 'PhysicsMeshFile', 'AnimFile') for n in nodes(r, c) if n.get('filename')], render=[n['filename'] for n in nodes(r, 'RenderMeshFile')],
                meshes=[n.get('name') for n in nodes(r, 'RenderMeshFile')], default=m(D[0]) if D else {}, whole=bool(D and D[0].get('use_global_default')) and D[0].get('global_default_material') or '',
                skins=[(g.get('name'), m(g)) for g in G], groups={g.get('name'): [[names(q) for q in c.get('meshes', [])] for c in nodes(g, 'BodyGroupChoice')] for g in nodes(r, 'BodyGroup')},
                lods=[[names(q) for q in g.get('mesh_references') or g.get('meshes') or []] for g in nodes(r, 'LODGroup')], hulls=len(list(nodes(r, 'PhysicsHullFile'))),
                refs=sorted(set(re.findall(r'"([^"\n]+/[^"\n]+\.(?:vmat|vmdl|vnmskel|vnmclip|vnmgraph|vagrp|vpcf|vsurf))"', open(path, encoding='utf8').read()))))


def smd_materials(path):
    L = open(path, encoding='utf8', errors='replace').read().split('triangles\n', 1)[-1].splitlines(); return {L[i].strip() for i in range(0, len(L) - 3, 4)} - {'end', ''}


def dmx_materials(files):
    """the materials named inside binary .dmx meshes (our guns): a skin may remap those directly"""
    return {x.decode().lower() for p in files if p.lower().endswith('.dmx') and os.path.exists(p) for x in re.findall(rb'[A-Za-z0-9_/]+\.vmat', open(p, 'rb').read())}


BARE = lambda s: re.sub(r'\.vmat$', '', s.lower()).split('/')[-1]


class Check:
    def __init__(self, out):
        sys.path[:0] = [REPO + '/tools', REPO + '/create']; import vpkdir
        self.out = out; self.have = staged(out); self.pak = {(p[:-2] if p.endswith('_c') else p).lower() for k in ('csgo', 'core') for p in vpkdir.read_dir('%s/game/%s/pak01_dir.vpk' % (CS2, k))}
        self.bad, self.notes, self.used = [], [], set(); self.models = {}

    def stock_source(self, p): return any(os.path.exists('%s/content/%s/%s' % (CS2, a, p)) for a in ('core', 'csgo', 'csgo_core'))

    def ask(self, p, who, picture=False):
        """p is named by who: is it there, and only once?"""
        k = p.lower().lstrip('/'); here = k in self.have; stock = k in self.pak or (picture and self.stock_source(k)); self.used.add(k)
        if here and stock: self.bad.append('%s: ours hides the game\'s own (named by %s)' % (p, who))
        if not here and not stock: self.bad.append('%s is missing (named by %s)' % (p, who))

    def run(self):
        for q in sorted(self.have):
            f = '%s/%s' % (self.out, q)
            if q.endswith('.vmat'):
                t = open(f, encoding='utf8', errors='replace').read()
                for v in re.findall(r'"([^"\n]+)"', t) :
                    if v.lower().endswith(IMAGE): self.ask(v, q, True)
                keys = re.findall(r'^\s*(?:"([^"]+)"|(\w+))\s+"', t, re.M); keys = [a or b for a, b in keys]; twice = sorted({k for k in keys if keys.count(k) > 1 and k.startswith('Texture')})
                if twice: self.bad.append('%s sets %s twice' % (q, ', '.join(twice)))
                if not re.search(r'shader"?\s+"\w+\.vfx"', t): self.bad.append(q + ' has no shader')
            elif q.endswith('.vtex'):
                for v in re.findall(r'"([^"\n]+)"', open(f, encoding='utf8', errors='replace').read()):
                    if v.lower().endswith(IMAGE): self.ask(v, q, True)
            elif q.endswith('.vpcf'):
                for v in re.findall(r'"([^"\n]+\.(?:vpcf|vtex|vmat|vmdl))"', open(f, encoding='utf8', errors='replace').read()): self.ask(v, q, True)
            elif q.endswith('.vmdl'):
                try: m = self.models[q] = model(f)
                except Exception as e: self.bad.append('%s cannot be read: %s' % (q, e)); continue
                for p in m['files'] + m['refs']: self.ask(p, q)
                known = set(m['meshes'])
                for g, C in m['groups'].items():
                    for c in C: self.bad += ['%s: body group %s names mesh %s that is not in it' % (q, g, n) for n in c if n and n not in known]
                for i, L in enumerate(m['lods']): self.bad += ['%s: LOD %d names mesh %s that is not in it' % (q, i, n) for n in L if n and n not in known]
                loose = known - {n for L in m['lods'] for n in L}
                if m['lods'] and loose: self.notes.append('%s: mesh in no LOD group: %s' % (q, ', '.join(sorted(loose))))
                have = {BARE(k) for k in m['default']}; to = {v.lower() for v in m['default'].values()}
                for p in m['render']:
                    s = '%s/%s' % (self.out, p)
                    if p.lower().endswith('.smd') and os.path.exists(s) and not m['whole']:
                        miss = {n for n in smd_materials(s) if BARE(n) not in have and n.lower() not in self.have}
                        if miss: self.bad.append('%s: material %s of %s goes nowhere' % (q, ', '.join(sorted(miss)), p.split('/')[-1]))
                for n, g in m['skins']: self.bad += ['%s: skin %s remaps from %s, which is not a material of the default skin' % (q, n, a) for a in g if a.lower() not in to and a.lower() not in dmx_materials('%s/%s' % (self.out, p) for p in m['render'])]
        return self

    def named(self, gen, js):
        """what the map's entities and the script ask for"""
        E = json.load(open(gen + '/mg_coldfront_entities.json', encoding='utf8')) if gen else []; n = set()
        for e in E:
            for v in [e] + [x for x in e.values() if isinstance(x, dict)]: n |= {(x, 'entity ' + (e.get('name') or e.get('cls', '?'))) for x in v.values() if isinstance(x, str) and re.search(r'\.(vmdl|vmat|vpcf)$', x)}
        if js: n |= {(x, 'the script') for x in re.findall(r'"((?:models|materials)/[^"\n]+\.(?:vmdl|vmat))"', open(js, encoding='utf8').read())}
        r = gen + '/run.json'
        if gen and os.path.exists(r): have = {x for x, _ in n}; n |= {(x, 'the map') for x in json.load(open(r, encoding='utf8')).get('own', []) if x not in have and not os.path.exists(gen + '/addon/' + x)}      # the sky lies in the map's own folder
        for p, who in sorted(n):
            if p.startswith('models/cf/crate/') and p.lower() not in self.have: self.notes.append('%s is named by the script and not made yet: no crate is put down until it is there' % p); continue
            self.ask(p, who)
        return len({p for p, _ in n})

    def built(self):
        """is a build made from the parts.json the script and the map use? Skins and body groups as promised there?"""
        for kind, f in BUILT.items():
            P = parts(kind)
            if os.path.exists(f) and P:
                B = models_of(f)
                for n in P:
                    if n not in B: continue
                    a, b = [{k: {x: (y if not isinstance(y, dict) else 0) for x, y in q.items() if x in ('pivot', 'pivots', 'pivot_hull', 'muzzle', 'rest_angles')} for k, q in m.get('parts', {}).items()} for m in (P[n], B[n])]
                    if a != b or P[n].get('points') != B[n].get('points'): self.bad.append('%s was built from another parts.json than models/%s/parts.json: build it again' % (n, kind))
            for n, m in P.items():
                for k, q in (m.get('parts') or {}).items():
                    v = self.models.get(str(q.get('model', '')).lower())
                    if v is None: continue
                    if q.get('skins') and len(q['skins']) != len(v['skins']) + 1: self.bad.append('%s: %d skins, parts.json says %d' % (q['model'], len(v['skins']) + 1, len(q['skins'])))
                    for g, c in (q.get('body_groups') or {}).items():
                        if len(v['groups'].get(g, [])) != len(c): self.bad.append('%s: body group %s has %d choices, parts.json says %d' % (q['model'], g, len(v['groups'].get(g, [])), len(c)))


def compile_list(out):
    """files for resourcecompiler, addon paths: materials before the models that show them"""
    F = [os.path.relpath(os.path.join(d, f), out).replace('\\', '/') for d, _, L in os.walk(out) for f in L]; return sorted((f for f in F if f.lower().endswith(ORDER)), key=lambda f: (ORDER.index(os.path.splitext(f)[1].lower()), f.lower()))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--stage', default=STAGE); ap.add_argument('--only', default=''); ap.add_argument('--skip', default='')
    ap.add_argument('--add', action='append', default=[], metavar='NAME=FOLDER'); ap.add_argument('--gen', default=''); ap.add_argument('--check', action='store_true'); a = ap.parse_args(argv)
    st = a.stage.rstrip('/'); out = st + '/own_addon'; src = {k: v for k, v in SOURCES.items() if (not a.only or k in a.only.split(',')) and k not in a.skip.split(',')}
    odd = [k for k in (a.only + ',' + a.skip).split(',') if k and k not in SOURCES]
    if odd: ap.error('no source called ' + ', '.join(odd))
    for q in a.add: n, f = q.split('=', 1); src[n] = (f.replace('\\', '/'), 'addon')
    os.makedirs(out, exist_ok=True); bad, info = ([], {}) if a.check else collect(src, out)
    C = Check(out).run(); C.built(); js = st + '/addon/maps/scripts/mg_coldfront.js'; n = C.named(a.gen.rstrip('/'), js if os.path.exists(js) else '') if a.gen else 0
    L = compile_list(out); lst = st + '/own_compile_list.txt'; open(lst, 'w', encoding='utf8', newline='\n').write('\n'.join(L) + '\n')
    idle = sorted(k for k in C.have if k.endswith(IMAGE + ('.vmat', '.smd', '.dmx')) and k not in C.used); up = [p for p in L if p != p.lower()]
    if idle: C.notes.append('%d files nothing here names (a map mesh may): %s' % (len(idle), ', '.join(idle[:4]) + (' ...' if len(idle) > 4 else '')))
    if up: C.notes.append('%d names with capitals, for example %s: a map must name them in small letters' % (len(up), up[0]))
    bad += sorted(set(C.bad)); json.dump(dict(sources=info, files=len(C.have), compile=len(L), models=len(C.models), errors=bad, notes=C.notes), open(st + '/own_addon.json', 'w', encoding='utf8'), indent=1)
    for t in C.notes: print('note: ' + t)
    for t in bad[:40]: print('BAD  ' + t)
    if len(bad) > 40: print('... %d more in own_addon.json' % (len(bad) - 40))
    print('%d models, %d materials%s; compile list %s (%d files). %s' % (len(C.models), sum(q.endswith('.vmat') for q in C.have), ', %d names asked for by map and script' % n if a.gen else '', lst, len(L), '%d problems' % len(bad) if bad else 'Every name is there once (checked offline)')); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
