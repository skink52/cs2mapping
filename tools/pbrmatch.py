"""Surface values for ported materials, taken from CS2's own materials (stage C step / stage D pass `pbr`).

Materials rebuilt from CS:GO (post_import_cleanup's colour-only vmats, assets.py's rebuilds) get CS2's default roughness 0.5, metalness 0
and a flat normal map. In CS2 that reads as a satin sheen on every surface, and CS:GO's own shine ($envmap, $phong) and bump maps are lost.
This pass gives each such material:

  normal     the CS:GO $bumpmap, converted (assets.convert_texture; $ssbump rebuilt as a real normal map)
  roughness  from the closest CS2 stock material: same texture name first, then the median of CS2 materials with the same
             surface property ($surfaceprop family); CS:GO shine cues override ($envmap with its mask and tint, $phong exponent);
             nothing known = Valve's own importer value (default_rough_s1import, 0.96)
  metalness  only from a same-name CS2 material, or a CS:GO metal that had a reflection ($envmap / $phong) where CS2's metal
             family is metallic; never on a guess, because a metallic surface has no diffuse colour and bakes darker
Only values are copied, never CS2's textures, so the colour stays the CS:GO one. A per-texel roughness texture is written when CS:GO
had a mask ($envmapmask, $basealphaenvmapmask, $normalmapalphaenvmapmask, the phong mask in the normal alpha).

  python pbrmatch.py index <dump.txt> <CS2 game/csgo/pak01_dir.vpk> <out.json>     build the stock index once (see build_index)
  python pbrmatch.py show <index.json> <csgo material path or texture>     what a material would match
  python pbrmatch.py port <addon> [--bsp <CS:GO bsp>] [--apply]           the step on an older port with no working root (dry run without
                                                                          --apply; backups in <root>/backups/pbr_ports/<addon>), with a self-check

The stock index lives next to the VPK copies: <root>/vpk/cs2_pbr_index.json. The step builds it itself (ensure_index, ~2 min) when it is
missing or older than CS2's pak01_dir.vpk; Source2Viewer-CLI from S2V_CLI or C:/source2/apps/s2v_cli_21.2. By hand:
  Source2Viewer-CLI.exe -i <CS2 game/csgo/pak01_dir.vpk> -e vmat_c -f materials/ -b DATA > dump.txt      (4 s)
  python pbrmatch.py index dump.txt <CS2 game/csgo/pak01_dir.vpk> <root>/vpk/cs2_pbr_index.json
"""
import os, re, sys, json, io, statistics

S1_ROUGH = 0.96          # Valve's importer: materials/default/default_rough_s1import.tga is 245/255
DEFAULT_ROUGH = ('default_rough.tga', 'default_rough_s1import.tga')
MIN_ROUGH = 0.20        # floor for any copied value: CS2's water family (0.03) on an opaque CS:GO water plane read as a mirror
SHINY_ROUGH = 0.30       # a full-strength CS:GO $envmap (tint 1, mask 1): a clear reflection

# CS:GO / CS2 surface properties -> family. Only the family is matched, so near names (metalvehicle, metal_box) share stats.
FAMILY = [
    ('glass', ('glass',)), ('water', ('water', 'slime', 'wade')), ('rubber', ('rubber', 'tire')),
    ('metal', ('metal', 'iron', 'steel', 'copper', 'alumin', 'tin_', 'chain', 'grate', 'ladder', 'vent', 'pipe', 'rail', 'canister', 'roller', 'popcan', 'paintcan', 'weapon')),
    ('flesh', ('flesh', 'skin')), ('foliage', ('foliage', 'leaves', 'leaf', 'bush', 'hedge', 'plant')),
    ('wood', ('wood', 'plank', 'crate', 'panel_wood')), ('brick', ('brick',)), ('concrete', ('concrete', 'cement', 'asphalt', 'cinder', 'stucco')),
    ('plaster', ('plaster', 'drywall', 'sheetrock')), ('tile', ('tile', 'ceramic', 'porcelain', 'pottery')), ('rock', ('rock', 'stone', 'boulder', 'gravel', 'marble')),
    ('dirt', ('dirt', 'mud', 'sand', 'grass', 'snow', 'ice')), ('cloth', ('cloth', 'carpet', 'fabric', 'paper', 'cardboard', 'rug')),
    ('plastic', ('plastic', 'computer', 'pvc')),
]

def family(sp):
    s = (sp or '').lower().replace('world.', '')
    for fam, words in FAMILY:
        if any(w in s for w in words): return fam
    return ''

def tex_stem(path):
    """materials/x/hr_brick_white_01_color_psd_e618d81f_Color1.png -> hr_brick_white_01 ; csgo 'brick/hr_brick/brick_h' -> brick_h"""
    b = os.path.basename(path.replace('\\', '/')).lower()
    b = re.sub(r'\.(png|tga|vtf|vtex|vtex_c|vmat|vmt)$', '', b)
    b = re.sub(r'_(tga|psd|png|jpg|jpeg|exr|tif)_[0-9a-f]{6,8}(_\w+)?$', '', b)
    return re.sub(r'_(color|colour|albedo|basecolor|diffuse|diff|dif|col|c)$', '', b)

# ------------------------------------------------------------------ stock index
# Where CS2 keeps the values (worked out 13 Dec 2026 against Source 2 Viewer's decompiled channels on 879 textures):
# roughness = blue of the normal texture (g_tNormal, g_tLayer1NormalRoughness, g_tNormal1); metalness = g_flMetalness, or green of
# g_tMetalness, or alpha of g_tColor with F_METALNESS_TEXTURE (csgo_complex), or blue of g_tHeight1 (csgo_environment).
SHADERS = ('csgo_complex', 'csgo_lightmappedgeneric', 'csgo_vertexlitgeneric', 'csgo_environment', 'csgo_simple')
ROUGH_TEX = ('g_tLayer1NormalRoughness', 'g_tNormal', 'g_tNormal1')

def parse_dump(path):
    """Source2Viewer-CLI -b DATA output for many vmat_c -> [{name, shader, ints, floats, tex, sp}]"""
    txt = open(path, encoding='utf-8', errors='replace').read()
    out = []
    for blk in txt.split('m_materialName = ')[1:]:
        d = {'name': blk.split('"')[1].lower(), 'shader': (re.search(r'm_shaderName = "([^"]+)"', blk) or [None, ''])[1],
             'ints': {k: int(v) for k, v in re.findall(r'm_name = "(\w+)"\s+m_nValue = (-?\d+)', blk)},
             'floats': {k: float(v) for k, v in re.findall(r'm_name = "(\w+)"\s+m_flValue = (-?[\d.e-]+)', blk)},
             'tex': {k: v.lower() for k, v in re.findall(r'm_name = "(\w+)"\s+m_pValue = resource:"([^"]+)"', blk)},
             'sp': (re.search(r'm_name = "PhysicsSurfaceProperties"\s+m_value = "([^"]*)"', blk) or [None, ''])[1]}
        out.append(d)
    return out

def build_index(dump, pak_dir, out, surf=None):
    """dump: Source2Viewer-CLI -i <pak01_dir.vpk> -e vmat_c -f materials/ -b DATA > dump.txt (4 s for all 8,600 materials)."""
    import vpk, vtexc
    v = vpk.VPK(pak_dir); d = os.path.dirname(pak_dir); stem = os.path.basename(pak_dir)[:-8]
    cache = {}
    def chan(tex, ch):
        if tex in cache: a = cache[tex]
        else:
            a = None
            p = tex + '_c'
            if p in v.files:
                arc = v.archive_of(p)
                try: a = vtexc.decode(v.read(p, {arc: os.path.join(d, '%s_%03d.vpk' % (stem, arc))} if arc not in (None, 0x7fff) else {}), 16, rgba=True)
                except Exception: a = None
            cache[tex] = a
        return None if a is None else float(a[..., ch].mean()) / 255.0
    rows = []; mats = parse_dump(dump)
    for i, m in enumerate(mats):
        if i % 500 == 0: print('indexed %d / %d' % (i, len(mats)), flush=True)
        sh = m['shader'].replace('.vfx', '')
        if sh not in SHADERS: continue
        rt = next((m['tex'][k] for k in ROUGH_TEX if k in m['tex']), None)
        rough = chan(rt, 2) if rt else None
        if rough is None: continue
        if 'g_tMetalness' in m['tex'] and 'default_metal' not in m['tex']['g_tMetalness']: metal = chan(m['tex']['g_tMetalness'], 1)
        elif m['ints'].get('F_METALNESS_TEXTURE') and 'g_tColor' in m['tex']: metal = chan(m['tex']['g_tColor'], 3)
        elif sh == 'csgo_environment' and 'g_tHeight1' in m['tex']: metal = chan(m['tex']['g_tHeight1'], 2)
        else: metal = m['floats'].get('g_flMetalness', 0.0)
        metal = metal or 0.0
        col = m['tex'].get('g_tColor') or m['tex'].get('g_tColor1') or ''
        rows.append({'path': m['name'], 'shader': sh, 'sp': m['sp'], 'fam': family(m['sp']),
                     'stems': sorted({tex_stem(col), tex_stem(m['name'])} - {''}), 'rough': round(rough, 3), 'metal': round(metal, 3)})
    fams = {}
    for fam in {r['fam'] for r in rows if r['fam']}:
        rs = [r for r in rows if r['fam'] == fam]
        fams[fam] = {'n': len(rs), 'rough': round(statistics.median(r['rough'] for r in rs), 3),
                     'metal': round(statistics.median(r['metal'] for r in rs), 3),
                     'metallic_share': round(sum(r['metal'] > 0.5 for r in rs) / len(rs), 3)}
    json.dump({'rows': rows, 'families': fams, 'surfaceprops': surf or []}, open(out, 'w'), indent=0)
    print('%d stock materials indexed (%d read) -> %s' % (len(rows), len(mats), out))
    for f, s in sorted(fams.items(), key=lambda x: -x[1]['n']): print('  %-9s n=%-5d rough %.2f  metal %.2f  metallic %.0f%%' % (f, s['n'], s['rough'], s['metal'], 100 * s['metallic_share']))

SKIP_PATHS = ('/sprays/', '/decals/', '/stickers/', '/weapons/', '/characters/', '/overlays/', '/effects/')

S2V = os.environ.get('S2V_CLI', 'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe')   # same default as probebake.py
CS2_PAK = os.environ.get('CS2_PAK', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/pak01_dir.vpk')

def ensure_index(index_path, pak=CS2_PAK, s2v=S2V):
    """Build the stock index when it is missing or older than CS2's pak01_dir.vpk (a CS2 update), so stage C needs no setup step.
    About 2 minutes. Returns None when the index is ready, else why not (an old index is still used if the rebuild fails)."""
    import subprocess
    have = os.path.exists(index_path)
    if have and (not os.path.exists(pak) or os.path.getmtime(index_path) >= os.path.getmtime(pak)) and _has_surf(index_path): return None
    if not (os.path.exists(pak) and os.path.exists(s2v)):
        return None if have else 'needs %s and %s (set S2V_CLI / CS2_PAK)' % (s2v, pak)
    dump = index_path + '.dump.txt'
    try:
        with open(dump, 'wb') as f:
            subprocess.run([s2v, '-i', pak, '-e', 'vmat_c', '-f', 'materials/', '-b', 'DATA'], stdout=f, stderr=subprocess.STDOUT, timeout=900, check=True)
        vs = subprocess.run([s2v, '-i', pak, '-f', 'surfaceproperties/surfaceproperties.vsurf_c', '-b', 'DATA'], capture_output=True, timeout=300)
        surf = sorted(set(re.findall(r'surfacePropertyName = "([^"]+)"', vs.stdout.decode('utf-8', 'replace'))))
        build_index(dump, pak, index_path + '.tmp', surf); os.replace(index_path + '.tmp', index_path)
    except Exception as ex:
        return None if have else 'building it failed: %s' % ex
    finally:
        if os.path.exists(dump): os.remove(dump)
    return None

def _has_surf(path):
    try: return bool(json.load(open(path)).get('surfaceprops'))
    except ValueError: return False

class Index:
    def __init__(s, path):
        d = json.load(open(path)); s.rows = d['rows']; s.fams = d['families']
        s.surf = {x.lower(): x for x in d.get('surfaceprops', [])}
        s.by_stem = {}
        for r in s.rows:
            for st in r['stems']: s.by_stem.setdefault(st, []).append(r)
    def by_name(s, csgo_mat, basetex):
        """Same texture or material name in CS2 (the CS:GO art, or CS2's remake of it)."""
        for st in (tex_stem(csgo_mat), tex_stem(basetex or '')):
            if not (len(st) >= 8 or ('_' in st and len(st) >= 6)): continue      # 'black', 'floor3': too generic to be the same art
            rows = [r for r in s.by_stem.get(st, []) if not any(x in r['path'] for x in SKIP_PATHS)]
            if rows: return sorted(rows, key=lambda r: tex_stem(r['path']) != st)[0]   # the material of that name before one reusing its texture
        return None

# ------------------------------------------------------------------ CS:GO cues
NUM = r'-?(?:\d+\.?\d*|\.\d+)'   # one number: '.05.05' (seen in a CS:GO vmt) reads as .05

def _lum(v, default=1.0):
    nums = [float(x) for x in re.findall(NUM, v or '')]
    if not nums: return default
    if len(nums) >= 3: return max(0.0, 0.2126 * nums[0] + 0.7152 * nums[1] + 0.0722 * nums[2])
    return nums[0]

def phong_rough(exp):
    """Blinn-Phong exponent -> perceptual GGX roughness: alpha^2 ~ 2/(n+2), roughness = sqrt(alpha)."""
    return max(0.2, min(S1_ROUGH, (2.0 / (max(1.0, exp) + 2.0)) ** 0.25))

def cue(shader, kv):
    """(strength 0..1, roughness at full mask, mask source or '') from CS:GO's own shine, or None when CS:GO had none."""
    if kv.get('$envmap') and kv['$envmap'].lower() not in ('0', ''):
        s = min(1.0, _lum(kv.get('$envmaptint'), 1.0))
        if s <= 0.02: return None
        mask = ('$envmapmask' if kv.get('$envmapmask') else '$basealphaenvmapmask' if kv.get('$basealphaenvmapmask') == '1'
                else '$normalmapalphaenvmapmask' if kv.get('$normalmapalphaenvmapmask') == '1' and kv.get('$bumpmap') else '')
        return s, SHINY_ROUGH + (S1_ROUGH - SHINY_ROUGH) * (1 - s), mask
    if kv.get('$phong') == '1':
        exp = float((re.findall(NUM, kv.get('$phongexponent') or '5') or ['5'])[0])
        boost = _lum(kv.get('$phongboost'), 1.0)
        r = phong_rough(exp); s = min(1.0, 0.5 + 0.25 * boost)
        mask = '$basemapalphaphongmask' if kv.get('$basemapalphaphongmask') == '1' else ('$bumpmap' if kv.get('$bumpmap') else '')
        return s, r, mask
    return None

# ------------------------------------------------------------------ the pass
def _vmat_text(c, rel):
    if rel in c.files: return c.files[rel].decode('utf-8', 'replace')
    p = os.path.join(c.content, rel)
    return open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else None

def _set(txt, key, value):
    """Replace `key "..."` (quoted or not, any indent) or add it after the shader line."""
    pat = re.compile(r'(?im)^(\s*)"?%s"?(\s+)"[^"]*"' % re.escape(key))
    m = pat.search(txt)
    if m: return txt[:m.start()] + '%s%s%s"%s"' % (m.group(1), key if not txt[m.start():m.end()].lstrip().startswith('"') else '"%s"' % key, m.group(2), value) + txt[m.end():]
    ms = re.search(r'(?im)^\s*("?)shader"?\s+"[^"]+"\s*$', txt)
    line = '\n\t"%s"\t\t"%s"' % (key, value) if ms.group(1) else '\n\t%s "%s"' % (key, value)   # the file's own style
    return txt[:ms.end()] + line + txt[ms.end():]

def _get(txt, key):
    m = re.search(r'(?im)^\s*"?%s"?\s+"([^"]*)"' % re.escape(key), txt)
    return m.group(1) if m else None

def _src_image(c, name):
    import vtf
    from texfix import _read_src
    raw = _read_src(c, 'materials/' + name.replace('\\', '/').lower().removeprefix('materials/').removesuffix('.vtf') + '.vtf')
    return vtf.decode(raw) if raw else None

def _mask_rough(c, kv, mask, r_full, s, rel_base):
    """Per-texel roughness PNG from a CS:GO mask: rough = 0.96 - (0.96 - r_full) * mask."""
    from PIL import Image, ImageOps
    if mask == '$envmapmask': img = _src_image(c, kv['$envmapmask']); ch = img.convert('L') if img else None
    elif mask in ('$basealphaenvmapmask', '$basemapalphaphongmask'):
        img = _src_image(c, kv.get('$basetexture', '')); ch = img.convert('RGBA').getchannel('A') if img else None
        if ch is not None and mask == '$basealphaenvmapmask': ch = ImageOps.invert(ch)     # LightmappedGeneric: specular *= 1 - base alpha
    else:
        img = _src_image(c, kv.get('$bumpmap', '')); ch = img.convert('RGBA').getchannel('A') if img else None
    if ch is None: return None
    lo, hi = ch.getextrema()
    k = (S1_ROUGH - r_full)
    if hi - lo < 4: return round(S1_ROUGH - k * (lo + hi) / 510.0, 3)   # a uniform mask: one value does the job
    lut = [int(round(255 * (S1_ROUGH - k * (v / 255.0)))) for v in range(256)]
    out = ch.point(lut); rel = rel_base + '_pbrrough.png'
    b = io.BytesIO(); out.save(b, 'PNG'); c.write(rel, b.getvalue())
    return rel

# CS:GO surface property -> CS2 when CS2 has no property of that name: by family (CS2 names from surfaceproperties.vsurf)
FAMILY_SURF = {'metal': 'metal', 'wood': 'Wood', 'brick': 'brick', 'concrete': 'concrete', 'plaster': 'plaster', 'tile': 'tile',
               'rock': 'rock', 'dirt': 'dirt', 'glass': 'glass', 'cloth': 'carpet', 'plastic': 'plastic', 'rubber': 'rubber', 'water': 'water',
               'flesh': 'flesh', 'foliage': 'foliage'}

def cs2_surface(sp, names):
    """CS:GO $surfaceprop -> the CS2 surface property name (CS2's spelling), or None for default / unknown."""
    if not sp or sp.lower() == 'default': return None
    hit = names.get(sp.lower())
    if hit: return hit
    f = FAMILY_SURF.get(family(sp))
    return names.get(f.lower(), f) if f else None

def _add_sysattr(txt, key, value):
    """Put `key value` in the material's SystemAttributes block (made if missing), in the file's own quoting style."""
    quoted = bool(re.search(r'(?im)^\s*"shader"', txt))
    q = (lambda k, v: '"%s"\t\t"%s"' % (k, v)) if quoted else (lambda k, v: '%s "%s"' % (k, v))
    m = re.search(r'(?im)^(\s*)"?SystemAttributes"?\s*\n\s*\{', txt)
    if m: return txt[:m.end()] + '\n%s\t%s' % (m.group(1), q(key, value)) + txt[m.end():]
    end = txt.rstrip().rfind('}')                                         # the Layer0 block's closing brace
    blk = '\t%s\n\t{\n\t\t%s\n\t}\n' % ('"SystemAttributes"' if quoted else 'SystemAttributes', q(key, value))
    return txt[:end] + blk + txt[end:]

def _num_pair(v, default):
    nums = re.findall(NUM, v or '')
    if not nums: return default
    return (float(nums[0]), float(nums[1] if len(nums) > 1 else nums[0]))

def surface_values(ix, mat, kv, sp_key='$surfaceprop', with_cue=True):
    """(roughness, metalness, why, hit, cue) for one material / layer from the index and the CS:GO keys (no mask textures)."""
    hit = ix.by_name(mat, kv.get('$basetexture')) if sp_key == '$surfaceprop' else None
    fam = family(kv.get(sp_key)); metal = 0.0
    if hit: rough = hit['rough']; metal = hit['metal']; why = 'name %s' % hit['path']
    elif fam in ix.fams: rough = ix.fams[fam]['rough']; why = 'family %s (%d stock)' % (fam, ix.fams[fam]['n'])
    else: rough = S1_ROUGH; why = 'no CS2 match: importer default'
    cu = cue('', kv) if with_cue else None
    return max(MIN_ROUGH, rough), metal, why, hit, cu

def _image(c, rel):
    from PIL import Image
    rel = rel.replace('\\', '/')
    raw = c.files.get(rel.lower()) or c.files.get(rel)
    p = os.path.join(c.content, rel)
    try: return Image.open(io.BytesIO(raw)) if raw is not None else (Image.open(p) if os.path.exists(p) else None)
    except Exception: return None

def looks_normal(img):
    """A tangent-space normal map averages near (128, 128, 255): blue well above half, red and green near the middle."""
    from PIL import ImageStat
    if img is None: return None
    img.draft('RGB', (64, 64)); r, g, b = ImageStat.Stat(img.convert('RGB').resize((32, 32))).mean
    return b >= 150 and abs(r - 128) <= 45 and abs(g - 128) <= 45

def _convert(c, assets, name, normal=False, ssb=False):
    try: return assets.convert_texture(c, c.src, name, normal, ssb) if c.src else None
    except Exception as ex: c.log.append('pbr: could not convert %s (%s)' % (name, ex)); return None

DEFAULT_NORMAL = 'materials\\default\\default_normal.tga'

def run(m, c, index_path=None, apply_normals=True):
    """Every ported vmat with a CS:GO vmt, in one pass, each part only where it is still missing (so reruns change nothing):
    surface property, detail texture, normal map, roughness / metalness (one-layer and two-layer materials)."""
    import assets
    from texfix import load_vmt
    index_path = index_path or os.path.join(c.root, 'vpk', 'cs2_pbr_index.json')
    err = ensure_index(index_path)
    if err: c.todo.append('pbr: no CS2 stock index, ported materials keep the default surface values: ' + err); return
    ix = Index(index_path)
    mats = set(assets.mesh_materials(m))
    for dp, _, fs in os.walk(os.path.join(c.content, 'materials')):      # model materials too: props were ported with the map
        for f in fs:
            if f.endswith('.vmat'): mats.add(os.path.relpath(os.path.join(dp, f), c.content).replace(os.sep, '/').lower())
    stats = {k: [] for k in ('name', 'family', 'cue', 'mask', 'normal', 'metal', 's1', 'layered', 'surf', 'surf_unknown', 'detail', 'detail_mode', 'badnormal', 'surf_renamed')}
    for mat in sorted(mats):
        if not mat.endswith('.vmat') or mat.startswith('materials/tools/') or mat.startswith('materials/dev/'): continue
        txt = _vmat_text(c, mat)
        if txt is None: continue
        shader, kv = load_vmt(c, mat[:-5] + '.vmt')
        if not kv: continue
        sh = (_get(txt, 'shader') or '').lower()
        base = os.path.basename(mat)[:-5]; new = txt; extra = []
        # surface property (footsteps, bullet impacts, bullet penetration): every shader, unlit ones still collide
        for key in ('PhysicsSurfaceProperties', 'PhysicsSurfaceProperties2'):            # a name CS2 doesn't know (raw CS:GO / map-defined) -> CS2's
            mm = re.search(r'(?im)^(\s*"?%s"?\s+")([^"]+)(")' % key, new)
            if mm and ix.surf and mm.group(2).lower() not in ix.surf:
                sp = cs2_surface(mm.group(2), ix.surf)
                if sp and sp.lower() in ix.surf:
                    new = new[:mm.start(2)] + sp + new[mm.end(2):]; extra.append('surface %s -> %s' % (mm.group(2), sp)); stats['surf_renamed'].append('%s %s->%s' % (base, mm.group(2), sp))
                else: stats['surf_unknown'].append('%s (%s)' % (base, mm.group(2)))
        if not re.search(r'(?i)PhysicsSurfaceProperties"?\s', new) and kv.get('$surfaceprop'):
            sp = cs2_surface(kv['$surfaceprop'], ix.surf)
            if sp:
                new = _add_sysattr(new, 'PhysicsSurfaceProperties', sp); extra.append('surface ' + sp)
                stats['surf'].append('%s %s' % (base, sp) if sp.lower() != kv['$surfaceprop'].lower() else base)
            elif kv['$surfaceprop'].lower() != 'default': stats['surf_unknown'].append('%s (%s)' % (base, kv['$surfaceprop']))
        if any(x in sh for x in ('unlit', 'water', 'sky', 'overlay', 'glass', 'refract', 'decal')):
            if new != txt: c.write(mat, new)
            continue
        # detail texture (CS:GO $detail, mod2x only: $detailblendmode 0 = F_DETAIL_TEXTURE 1, as Valve's importer writes it)
        if kv.get('$detail') and ('csgo_complex' in sh or 'csgo_vertexlitgeneric' in sh) and not re.search(r'(?i)TextureDetail"?\s', new):
            mode = (kv.get('$detailblendmode') or '0').strip()
            if mode != '0': stats['detail_mode'].append('%s (mode %s)' % (base, mode))
            elif c.src:
                d = _convert(c, assets, kv['$detail'])
                if d:
                    sx, sy = _num_pair(kv.get('$detailscale'), (4.0, 4.0))
                    bf = _num_pair(kv.get('$detailblendfactor'), (1.0, 1.0))[0]
                    for k, v in (('F_DETAIL_TEXTURE', '1'), ('TextureDetail', d.replace('/', '\\')), ('g_vDetailTexCoordScale', '[%g %g]' % (sx, sy)),
                                 ('g_flDetailBlendFactor', '%g' % bf)):
                        new = _set(new, k, v)
                    stats['detail'].append(base); extra.append('detail ' + os.path.basename(d))
        if extra: new = re.sub(r'(?m)\A', '// pbr+: %s\n' % '; '.join(extra), new, count=1)
        # two-layer blend materials: each layer's roughness from its own surface property, CS:GO shine on both
        if re.search(r'(?i)TextureLayer\dColor', new):
            if '// pbr:' not in new and re.search(r'(?i)TextureLayer1Roughness"?\s+"[^"]*default_rough', new):
                why = []
                for n, spk in ((1, '$surfaceprop'), (2, '$surfaceprop2' if kv.get('$surfaceprop2') else '$surfaceprop')):
                    rough, _, w, _, cu = surface_values(ix, mat, kv, spk)
                    if cu: rough = min(rough, cu[1]); w += '; CS:GO shine %.2f' % cu[0]
                    new = _set(new, 'TextureLayer%dRoughness' % n, '[%.3f %.3f %.3f 0.000]' % ((rough,) * 3)); why.append('layer %d %s' % (n, w))
                new = re.sub(r'(?m)\A', '// pbr: %s\n' % '; '.join(why), new, count=1); stats['layered'].append(base)
            if new != txt: c.write(mat, new)
            continue
        # a TextureNormal that is not a normal map (older converters pointed decals / props at their mask or colour texture)
        nrm = (_get(new, 'TextureNormal') or '')
        if nrm and not nrm.startswith('[') and 'default_normal' not in nrm.lower() and looks_normal(_image(c, nrm)) is False:
            r = _convert(c, assets, kv['$bumpmap'], True, kv.get('$ssbump') == '1') if kv.get('$bumpmap') else None
            r = r if r and r.replace('\\', '/').lower() != nrm.replace('\\', '/').lower() and looks_normal(_image(c, r)) else None
            new = _set(new, 'TextureNormal', (r or DEFAULT_NORMAL).replace('/', '\\'))
            stats['badnormal'].append('%s (%s -> %s)' % (base, os.path.basename(nrm), os.path.basename(r) if r else 'flat'))
            new = re.sub(r'(?m)\A', '// pbr+: TextureNormal %s was not a normal map\n' % os.path.basename(nrm), new, count=1)
        rough_now = (_get(new, 'TextureRoughness') or '').replace('\\', '/').lower()
        if '// pbr:' in new or '_pbrrough' in new or (rough_now and not rough_now.endswith(DEFAULT_ROUGH) and not rough_now.startswith('[')):
            if new != txt: c.write(mat, new)                                # done before, or a real roughness map: leave the values
            continue
        why = []
        # normal map
        nrm = (_get(new, 'TextureNormal') or '').lower()
        if apply_normals and kv.get('$bumpmap') and (not nrm or 'default_normal' in nrm or nrm.startswith('[')):
            r = _convert(c, assets, kv['$bumpmap'], True, kv.get('$ssbump') == '1')
            if r and looks_normal(_image(c, r)) is False: stats['badnormal'].append('%s ($bumpmap %s is not a normal map: left flat)' % (base, os.path.basename(r))); r = None
            if r:
                new = _set(new, 'TextureNormal', r.replace('/', '\\')); stats['normal'].append(base); why.append('normal ' + os.path.basename(r))
        # roughness / metalness
        rough, metal, w, hit, cu = surface_values(ix, mat, kv)
        why.append(w); stats['name' if hit else 'family' if w.startswith('family') else 's1'].append(base)
        fam = family(kv.get('$surfaceprop'))
        rough_val = '[%.3f %.3f %.3f 0.000]' % ((rough,) * 3)
        if cu:
            s, r_full, mask = cu
            stats['cue'].append(base); why.append('CS:GO shine %.2f -> %.2f' % (s, r_full))
            try: rel = _mask_rough(c, kv, mask, r_full, s, os.path.splitext(mat)[0]) if mask else None
            except Exception as ex: rel = None; c.log.append('pbr: %s mask unreadable (%s)' % (base, ex))
            if isinstance(rel, str): rough_val = rel.replace('/', '\\'); stats['mask'].append(base); why.append('mask ' + mask)
            else:
                r = r_full if rel is None else rel                   # no mask / unreadable: full strength; uniform mask: its value
                rough_val = '[%.3f %.3f %.3f 0.000]' % ((min(rough, r),) * 3)
            if not hit and fam == 'metal' and ix.fams.get('metal', {}).get('metallic_share', 0) >= 0.5:
                metal = round(s * ix.fams['metal']['metal'], 3)
        if metal > 0.05: stats['metal'].append('%s %.2f' % (base, metal))
        new = _set(new, 'TextureRoughness', rough_val)
        new = _set(new, 'TextureMetalness', '[%.3f %.3f %.3f 0.000]' % ((metal,) * 3))
        new = re.sub(r'(?m)\A', '// pbr: %s\n' % '; '.join(why), new, count=1)
        if new != txt: c.write(mat, new)
    n = sum(len(stats[k]) for k in ('name', 'family', 's1'))
    c.log.append('pbr: %d ported materials given CS2 surface values: %d by CS2 name, %d by surface family, %d importer default; '
                 '%d with CS:GO shine (%d per-texel masks), %d normal maps restored, metallic: %s; %d two-layer blends'
                 % (n, len(stats['name']), len(stats['family']), len(stats['s1']), len(stats['cue']), len(stats['mask']),
                    len(stats['normal']), ', '.join(stats['metal']) or 'none', len(stats['layered'])))
    c.log.append('pbr: %d surface properties set from CS:GO $surfaceprop (footsteps, impacts, bullet penetration)%s; %d detail textures restored'
                 % (len(stats['surf']), (': renamed ' + ', '.join(x for x in stats['surf'] if ' ' in x)) if any(' ' in x for x in stats['surf']) else '',
                    len(stats['detail'])))
    if stats['name']: c.log.append('pbr: matched by CS2 name: ' + ', '.join(stats['name']))
    if stats['surf_unknown']: c.log.append('pbr: CS:GO surface properties with no CS2 equivalent (left default): ' + ', '.join(stats['surf_unknown']))
    if stats['badnormal']: c.log.append('pbr: normal maps that were not normal maps, replaced: ' + ', '.join(stats['badnormal']))
    if stats['surf_renamed']: c.log.append('pbr: surface properties CS2 does not know, renamed: ' + ', '.join(stats['surf_renamed']))
    if stats['detail_mode']: c.log.append('pbr: detail textures with a blend mode other than mod2x left out: ' + ', '.join(stats['detail_mode']))

# ------------------------------------------------------------------ older ports (no working root): python pbrmatch.py port <addon> ...
CS2_ROOT = os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive')

def _port_source(c, csgo_vpk, loose):
    """assets.Source with one more fallback: the loose CS:GO files in CS2's csgo folder (where run_import.bat unpacked older ports'
    embedded materials, and where autoport stages VPK files)."""
    import assets
    class PortSource(assets.Source):
        def has(s, path): return super().has(path) or os.path.isfile(os.path.join(loose, path.lower()))
        def read(s, path):
            path = path.lower(); lp = os.path.join(loose, path)
            if path not in s.local and os.path.isfile(lp):
                with open(lp, 'rb') as f: return f.read()
            return super().read(path)
    return PortSource(c, csgo_vpk, {})

def unpack_bsp_materials(bsp, dest):
    """materials/*.vmt|vtf from the BSP's pakfile into dest (the embedded folder Source reads). Returns the count."""
    import texlights
    z = texlights.Bsp(bsp).pakfile(); n = 0
    if z is None: return 0
    for info in z.infolist():
        name = info.filename.replace('\\', '/').lower()
        parts = [x for x in name.split('/') if x not in ('', '.')]
        if not name.startswith('materials/') or '..' in parts or ':' in name or not name.endswith(('.vmt', '.vtf')): continue
        out = os.path.join(dest, *parts); os.makedirs(os.path.dirname(out), exist_ok=True)
        with z.open(info) as s, open(out, 'wb') as d: d.write(s.read())
        n += 1
    return n

def _const(v):
    m = re.match(r'\[\s*([-\d.]+)', v or '')
    return float(m.group(1)) if m else None

def check_written(c, ix):
    """Self-check of what run() wrote, without anyone looking: values in range, restored normal maps that are normal maps, masks with a
    range, detail textures that exist, surface properties CS2 knows. -> list of problem strings (empty = fine)."""
    from PIL import Image
    bad = []
    for rel, data in c.files.items():
        if not rel.endswith('.vmat'): continue
        t = data.decode('utf-8', 'replace'); b = os.path.basename(rel)[:-5]
        for k in ('TextureRoughness', 'TextureMetalness', 'TextureLayer1Roughness', 'TextureLayer2Roughness'):
            v = _get(t, k) or ''
            if v.startswith('['):
                x = _const(v)
                lo = 0.0 if 'Metal' in k else 0.2
                if x is None or not (lo <= x <= 1.0): bad.append('%s: %s %s out of range' % (b, k, v))
                if 'Metal' in k and x and x > 0.05 and '// pbr: name ' not in t: bad.append('%s: metallic %.2f with no same-name CS2 material' % (b, x))
        for k in ('TextureNormal', 'TextureRoughness', 'TextureDetail'):
            v = (_get(t, k) or '').replace('\\', '/')
            if not v or v.startswith('[') or 'default' in v.lower(): continue
            raw = c.files.get(v.lower()) or c.files.get(v)
            path = os.path.join(c.content, v)
            if raw is None and not os.path.exists(path): bad.append('%s: %s %s does not exist' % (b, k, v)); continue
            try:
                im = Image.open(io.BytesIO(raw)) if raw is not None else Image.open(path)
                from PIL import ImageStat
                im.draft('RGB', (64, 64)); mr, mg, mb = ImageStat.Stat(im.convert('RGB').resize((32, 32))).mean
            except Exception as ex: bad.append('%s: %s %s unreadable (%s)' % (b, k, v, ex)); continue
            if k == 'TextureNormal' and (mb < 150 or abs(mr - 128) > 45 or abs(mg - 128) > 45):
                bad.append('%s: restored normal map does not look like one (mean %d %d %d)' % (b, mr, mg, mb))
        sp = re.search(r'(?i)PhysicsSurfaceProperties"?\s+"([^"]+)"', t)
        if sp and ix.surf and sp.group(1).lower() not in ix.surf: bad.append('%s: surface property %s unknown to CS2' % (b, sp.group(1)))
    return bad

def port(addon, bsp=None, apply=False, root=r'C:\source1\cs2port\work', scratch=None, backup=None):
    """The pbr step on a port that has no working root left: materials from the BSP's pakfile, CS:GO's VPK and the loose csgo folder files.
    Dry run unless apply; apply backs up every file it replaces under backup/<addon>/ first. -> (log lines, self-check problems, files)"""
    import stage_c, vpk, shutil
    scratch = scratch or os.path.join(root, 'pbr_ports'); backup = backup or os.path.join(root, 'backups', 'pbr_ports')
    c = stage_c.Ctx(addon, scratch)
    c.content = os.path.join(CS2_ROOT, 'content', 'csgo_addons', addon)
    if not os.path.isdir(c.content): sys.exit('no addon content at ' + c.content)
    emb = os.path.join(scratch, 'embedded', addon)
    if bsp and not os.path.isdir(emb): print('%d CS:GO materials unpacked from %s' % (unpack_bsp_materials(bsp, emb), os.path.basename(bsp)))
    c.src = _port_source(c, vpk.VPK(os.path.join(root, 'vpk', 'csgo_pak01_dir.vpk')), os.path.join(CS2_ROOT, 'csgo'))
    class NoMap: E = []
    index_path = os.path.join(root, 'vpk', 'cs2_pbr_index.json')
    run(NoMap(), c, index_path)
    problems = check_written(c, Index(index_path)) if os.path.exists(index_path) else ['no index']
    if c.need: problems.append('CS:GO VPK chunks not staged, some materials skipped: %s' % sorted(c.need)[:10])
    if apply and c.files:
        for rel, data in sorted(c.files.items()):
            dst = os.path.join(c.content, rel)
            if os.path.exists(dst):
                b = os.path.join(backup, addon, rel)
                if not os.path.exists(b): os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copyfile(dst, b)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f: f.write(data)
        log = os.path.join(c.content, 'maps', addon + '_cleanup_log.txt')
        if os.path.isdir(os.path.dirname(log)):
            with open(log, 'a', encoding='utf-8') as f:
                f.write('\n== pbr (pbrmatch.py port)\n' + ''.join('- %s\n' % x for x in c.log) + ''.join('- TO CHECK: %s\n' % x for x in c.todo + problems))
    return c.log + ['TO CHECK: ' + x for x in c.todo], problems, c.files

def show(index_path, name):
    ix = Index(index_path); hit = ix.by_name(name, name)
    print('name match:', json.dumps(hit) if hit else 'none')
    for f, s in sorted(ix.fams.items()): print('  family %-9s %s' % (f, s))

if __name__ == '__main__':
    if len(sys.argv) >= 5 and sys.argv[1] == 'index': build_index(sys.argv[2], sys.argv[3], sys.argv[4])
    elif len(sys.argv) >= 4 and sys.argv[1] == 'show': show(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 3 and sys.argv[1] == 'port':
        import argparse
        ap = argparse.ArgumentParser(prog='pbrmatch.py port'); ap.add_argument('addon'); ap.add_argument('--bsp'); ap.add_argument('--apply', action='store_true')
        ap.add_argument('--root', default=r'C:\source1\cs2port\work'); ap.add_argument('--scratch'); ap.add_argument('--backup')
        a = ap.parse_args(sys.argv[2:])
        lines, problems, files = port(a.addon, a.bsp, a.apply, a.root, a.scratch, a.backup)
        print('\n'.join(lines)); print('%d files %s' % (len(files), 'written' if a.apply else '(dry run)'))
        print('SELF-CHECK: ' + ('OK' if not problems else '%d problem(s)\n  ' % len(problems) + '\n  '.join(problems)))
    else: print(__doc__)
