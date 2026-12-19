"""Real texture sizes for materials, so face texture parameters (world units per texel, shift in texels) match the texture Hammer shows.

  size(material, addon=None, fallback=(1024, 1024)) -> (w, h)
  python create/texsize.py <material.vmat>... [--addon <name or content folder>]

Looked up in this order; the first that answers wins:
  1. the addon's content vmat: the PNG / TGA its TextureColor names (image header only);
  2. the compiled vmat_c, in the addon's game folder or CS2's pak01: the width / height in the header of its first colour texture's
     vtex_c, picked by name (color / colour / albedo / diffuse; textures generated from a constant, `_vmat_g_`, are skipped), read
     with create/vtexread.py's pak01 reader and reference list (the header only, nothing is decoded);
  3. a table of tool materials: toolsskybox 128, toolslightmapres 64, toolstrigger 64 are the sizes implied by Valve's Hammer-saved
     addon_template vmap (measured offline from it, 19 Dec 2026; a measurement, not a test level). toolsnodraw 64 is an assumption:
     no toolsnodraw face is in that vmap, so it is not measured (Untested);
  4. fallback, with one warning per material on stderr.
Answers from 1 and 2 are cached in JSON (TEXSIZE_CACHE, else ~/.cache/cs2mapping/texsize.json; never in git), checked against the
files' modification times. TEXSIZE_NO_PAK=1 (or texsize.USE_PAK = False) skips pak01.

addon: an addon name (under CS2_ROOT's content/game csgo_addons) or a content addon folder (its game folder is the same path with
content -> game). vmesh.tex_size() calls this when vmesh.TEX_SIZE has no entry for the material.
"""
import json, os, re, struct, sys

CS2_ROOT = os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive')
USE_PAK = os.environ.get('TEXSIZE_NO_PAK', '') not in ('1', 'true', 'yes')
TOOLS = {'toolsskybox': (128, 128), 'toolslightmapres': (64, 64), 'toolstrigger': (64, 64), 'toolsnodraw': (64, 64)}
TOOLS_NOTE = {m: "measured from Valve's addon_template vmap, 19 Dec 2026" for m in ('toolsskybox', 'toolslightmapres', 'toolstrigger')}
TOOLS_NOTE['toolsnodraw'] = 'assumed, not measured (no toolsnodraw face in the addon_template vmap); Untested'

_warned = set()
_cache = None


def cache_path():
    return os.environ.get('TEXSIZE_CACHE') or os.path.join(os.path.expanduser('~'), '.cache', 'cs2mapping', 'texsize.json')


def _load():
    global _cache
    if _cache is None:
        try:
            with open(cache_path(), encoding='utf-8') as f: _cache = json.load(f)
        except (OSError, ValueError):
            _cache = {}
    return _cache


def _save():
    p = cache_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(_cache, f, indent=0, sort_keys=True)
        os.replace(tmp, p)
    except OSError:
        pass


def _norm(material):
    m = material.replace('\\', '/').lstrip('/')
    if not m.lower().startswith('materials/'): m = 'materials/' + m
    if not m.lower().endswith('.vmat'): m += '.vmat'
    return m


def addon_dirs(addon):
    """(content folder, game folder) of an addon name or content folder; either may be None"""
    if not addon: return None, None
    if os.path.isdir(addon) or os.path.sep in addon or '/' in addon:
        content = os.path.normpath(addon)
        parts = content.split(os.sep); low = [x.lower() for x in parts]
        game = None
        for i in range(len(parts) - 1):
            if low[i] == 'content' and low[i + 1] == 'csgo_addons':
                game = os.sep.join(parts[:i] + ['game'] + parts[i + 1:]); break
        return content, game
    return (os.path.join(CS2_ROOT, 'content', 'csgo_addons', addon), os.path.join(CS2_ROOT, 'game', 'csgo_addons', addon))


def vtex_header(data):
    """(width, height) from a vtex_c's DATA block header (the layout create/vtexread.py's decode_vtex reads)"""
    _size, _hv, _ver, boff, bcount = struct.unpack_from('<IHHII', data, 0)
    for k in range(bcount):
        p = 8 + boff + k * 12
        tag, off, _sz = struct.unpack_from('<4sII', data, p)
        if tag == b'DATA':
            w, h = struct.unpack_from('<HH', data, p + 4 + off + 20)
            return int(w), int(h)
    raise ValueError('no DATA block')


def colour_ref(refs):
    """the first colour texture of a vmat_c's texture references (vtexread.refs order), or None (an ao / normal map alone may be a
    tiny default such as materials/default/default_normal, so it is not used). Textures the compiler
    generates from a material constant (`_vmat_g_` in the name, e.g. toolsgrey's 4 x 4 tcolor) say nothing about the size Hammer
    maps the face with (Untested which size Hammer uses for them), so they are skipped and the lookup goes on to the tool table."""
    refs = [r for r in refs if '_vmat_g_' not in r.rsplit('/', 1)[-1].lower()]
    for r in refs:
        base = r.rsplit('/', 1)[-1].lower()
        if 'color' in base or 'colour' in base or '_albedo' in base or '_diffuse' in base: return r
    return None


def _from_content(content, mat):
    vmat = os.path.join(content, *mat.split('/'))
    if not os.path.isfile(vmat): return None
    with open(vmat, encoding='utf-8', errors='replace') as fh: txt = fh.read()
    m = re.search(r'"?TextureColor"?\s*=?\s*"([^"]+)"', txt)
    if not m: return None
    img = os.path.join(content, *m.group(1).replace('\\', '/').lstrip('/').split('/'))
    if not os.path.isfile(img): return None
    from PIL import Image
    with Image.open(img) as im: w, h = im.size
    return (w, h), [vmat, img]


def _pak_read(path):
    if not USE_PAK: return None
    try:
        import vtexread
        if path not in vtexread.index(): return None
        return vtexread.vpk_read(path)
    except Exception:
        return None


def _pak_file():
    try:
        import vtexread
        p = os.path.join(vtexread.VPK_DIR, 'pak01_dir.vpk')
        return p if os.path.isfile(p) else None
    except Exception:
        return None


def _from_compiled(game, mat):
    import vtexread
    def read(rel):
        if game:
            f = os.path.join(game, *rel.split('/'))
            if os.path.isfile(f):
                with open(f, 'rb') as h: return h.read(), f
        d = _pak_read(rel)
        return (d, _pak_file()) if d is not None else (None, None)
    data, src = read(mat + '_c')
    if data is None: return None
    ref = colour_ref(vtexread.refs(data))
    if not ref: return None
    tdata, tsrc = read(ref + '_c')
    if tdata is None: return None
    try:
        return vtex_header(tdata), [x for x in (src, tsrc) if x]
    except (struct.error, ValueError):
        return None


def _stamp(files):
    out = []
    for f in files:
        try: out.append([f, os.path.getmtime(f)])
        except OSError: out.append([f, None])
    return out


def lookup(material, addon=None):
    """(w, h, source) or None, without the fallback; source is 'content', 'compiled' or 'tools'"""
    mat = _norm(material)
    content, game = addon_dirs(addon)
    key = '%s|%s' % (os.path.normcase(content or ''), mat.lower())
    c = _load().get(key)
    if c and all(os.path.isfile(f) and os.path.getmtime(f) == t for f, t in c['deps']) and c['deps']:
        return c['w'], c['h'], c['source']
    for source, fn, root in (('content', _from_content, content), ('compiled', _from_compiled, game)):
        if source == 'content' and not root: continue
        r = fn(root, mat)
        if r:
            (w, h), deps = r
            _cache[key] = {'w': w, 'h': h, 'source': source, 'deps': _stamp(deps)}
            _save()
            return w, h, source
    stem = mat.rsplit('/', 1)[-1][:-5].lower()
    if stem in TOOLS: return TOOLS[stem] + ('tools',)
    return None


def size(material, addon=None, fallback=(1024, 1024)):
    """(w, h) pixels of a material's colour texture; see the module docstring for the order"""
    r = lookup(material, addon)
    if r: return r[0], r[1]
    if material not in _warned:
        _warned.add(material)
        print('texsize: %s: no texture found, assuming %d x %d' % (material, fallback[0], fallback[1]), file=sys.stderr)
    return tuple(fallback)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='texture size of materials (content image, compiled vtex_c header, tool table)')
    ap.add_argument('materials', nargs='+')
    ap.add_argument('--addon', help='addon name or content addon folder')
    a = ap.parse_args()
    for m in a.materials:
        r = lookup(m, a.addon)
        print('%s\t%s' % (m, '%d x %d (%s)' % r if r else 'not found'))
