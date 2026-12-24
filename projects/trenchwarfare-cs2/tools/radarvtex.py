"""The one way a radar .vtex is written here, and the check for it: lossless (BGRA8888, as Valve's own radars), one mip, no LOD, never
compiled below the picture's own size. skink52's rule, 24 Dec 2026: a radar never loses quality in the game.

  python radarvtex.py <content addon folder | overheadmaps folder | file.vtex> [...]    check: one line per problem, exit 1 when there is one

From Python: save(content, map, image) writes <map>_radar_psd.png and its .vtex; text(picture, size) -> the .vtex text; problems(text, size)
-> what is wrong with one; check(folder) -> every radar of an addon; size_of(picture) -> (width, height) of a .png / .tga / .psd.

Compiled and compared pixel by pixel, 24 Dec 2026: .png and .tga come out identical, alpha and the colour under alpha 0 included; a .psd
source is read one step off in about half of the values, so it is not used. A HUD css that names the radar must name the .vtex
(file://{images}/overheadmaps/<map>_radar_psd.vtex): naming a .psd makes the compiler write its own DXT5 over the lossless file. Python standard library only: ci/check_repo.py runs it, projects carry a copy
(create/libsync.json). tools/radarfix.py corrects and compiles the radars of installed addons.
AI-generated code.
"""
import os, re, struct, sys

DIR = 'panorama/images/overheadmaps'
FORMAT = 'BGRA8888'
LOSSLESS = ('BGRA8888', 'RGBA8888')     # 8 bits a channel, nothing thrown away; everything else (BC7, DXT1, DXT5 ...) is block compression
PICTURES = ('.png', '.tga', '.psd')

TEXT = '''<!-- dmx encoding keyvalues2_noids 1 format vtex 1 -->
"CDmeVtex"
{
    "m_inputTextureArray" "element_array"
    [
        "CDmeInputTexture"
        {
            "m_name" "string" "SheetTexture"
            "m_fileName" "string" "%(file)s"
            "m_colorSpace" "string" "srgb"
            "m_typeString" "string" "2D"
            "m_imageProcessorArray" "element_array"
            [
            ]
        }
    ]
    "m_outputTypeString" "string" "2D"
    "m_outputFormat" "string" "%(format)s"
    "m_outputClearColor" "vector4" "0 0 0 0"
    "m_nOutputMinDimension" "int" "0"
    "m_nOutputMaxDimension" "int" "%(size)d"
    "m_textureOutputChannelArray" "element_array"
    [
        "CDmeTextureOutputChannel"
        {
            "m_inputTextureArray" "string_array"
            [
                "SheetTexture"
            ]
            "m_srcChannels" "string" "rgba"
            "m_dstChannels" "string" "rgba"
            "m_mipAlgorithm" "CDmeImageProcessor"
            {
                "m_algorithm" "string" ""
                "m_stringArg" "string" ""
                "m_vFloat4Arg" "vector4" "0 0 0 0"
            }
            "m_outputColorSpace" "string" "srgb"
        }
    ]
    "m_vClamp" "vector3" "0 0 0"
    "m_bNoLod" "bool" "1"
}
'''


def text(picture, size, fmt=FORMAT):
    """the .vtex for one radar picture. picture: its path under the content addon; size: its longer side in pixels"""
    return TEXT % dict(file=picture, format=fmt, size=int(size))


def save(content, name, image):
    """<content>/panorama/images/overheadmaps/<name>_radar_psd.png and .vtex from a Pillow image; returns the .vtex path"""
    p = os.path.join(content, DIR, name + '_radar_psd'); os.makedirs(os.path.dirname(p), exist_ok=True)
    image.save(p + '.png')
    with open(p + '.vtex', 'w', newline='\n') as f: f.write(text('%s/%s_radar_psd.png' % (DIR, name), max(image.size)))
    return p + '.vtex'


def size_of(path):
    """(width, height) from the header of a .png, .tga or .psd"""
    with open(path, 'rb') as f: h = f.read(32)
    if h[:8] == b'\x89PNG\r\n\x1a\n': return struct.unpack('>II', h[16:24])
    if h[:4] == b'8BPS': return struct.unpack('>II', h[14:22])[::-1]
    if path.lower().endswith('.tga'): return struct.unpack('<HH', h[12:16])
    raise ValueError('%s: not a png, tga or psd' % path)


def _all(t, key): return re.findall(r'"%s"\s+"\w+"\s+"([^"]*)"' % key, t)


def problems(t, size=None):
    """what would cost this radar quality: a list of sentences, empty when it is lossless. size: the picture's longer side, when known"""
    out = []
    f = _all(t, 'm_outputFormat')
    if not f: out.append('no m_outputFormat: the compiler picks the format')
    out += ['m_outputFormat %s loses quality (use %s)' % (x, FORMAT) for x in f if x not in LOSSLESS]
    for x in _all(t, 'm_nOutputMaxDimension'):
        n = int(x) if x.lstrip('-').isdigit() else None
        if n is None: continue                                                    # a template's placeholder
        if size and 0 < n < size: out.append('m_nOutputMaxDimension %d shrinks the %d px picture' % (n, size))
    if '1' not in _all(t, 'm_bNoLod'): out.append('m_bNoLod is not 1: the texture quality setting may lower it')
    out += ['m_algorithm %s makes mips (leave it empty)' % x for x in _all(t, 'm_algorithm') if x not in ('', 'None')]
    out += ['%s: a .psd is read one step off, use a .png' % x for x in _all(t, 'm_fileName') if x.lower().endswith('.psd')]
    out += ['m_colorSpace / m_outputColorSpace %s (srgb keeps the values)' % x for x in _all(t, 'm_colorSpace') + _all(t, 'm_outputColorSpace') if x != 'srgb']
    return out


def check(folder):
    """(number of radars, [(file, problem)]) of a content addon folder or an overheadmaps folder"""
    d = os.path.join(folder, DIR); d = d if os.path.isdir(d) else folder
    names = sorted(os.listdir(d)) if os.path.isdir(d) else []
    out, used, n = [], set(), 0
    for f in names:
        if not f.lower().endswith('.vtex'): continue
        n += 1
        with open(os.path.join(d, f), encoding='utf-8', errors='replace') as h: t = h.read()
        size = None
        for src in _all(t, 'm_fileName'):
            s = src.replace('\\', '/').split('/')[-1]; used.add(s.lower())
            hit = next((x for x in names if x.lower() == s.lower()), None)
            if not hit: out.append((f, 'its picture %s is not there' % src)); continue
            try: size = max(size or 0, *size_of(os.path.join(d, hit)))
            except (ValueError, struct.error): out.append((f, 'its picture %s cannot be read' % src))
        out += [(f, p) for p in problems(t, size)]
    for f in names:                                                               # <map>_radar.psd / .png that no .vtex names
        base, ext = os.path.splitext(f)
        if ext.lower() not in PICTURES or f.lower() in used: continue
        if (base + '_' + ext[1:] + '.vtex').lower() in [x.lower() for x in names]: continue
        if re.search(r'_radar$', base, re.I) and ext.lower() == '.psd' or re.search(r'_radar_psd$', base, re.I):
            n += 1; out.append((f, 'no .vtex: the compiler picks a lossy format (DXT5)'))
    for r, _, fs in os.walk(os.path.join(folder, 'panorama', 'styles')):
        for f in fs:
            if not f.lower().endswith('.css'): continue
            with open(os.path.join(r, f), encoding='utf-8', errors='replace') as h: t = h.read()
            out += [(f, 'names %s: the compiler writes DXT5 over the radar, name the _radar_psd.vtex' % x) for x in re.findall(r'overheadmaps/([\w.\-]+_radar\.(?:psd|png|tga))', t)]
    return n, out


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if not a or a[0] in ('-h', '--help'): sys.exit(__doc__)
    bad = total = 0
    for p in a:
        if p.lower().endswith('.vtex'):
            n, probs = check(os.path.dirname(os.path.abspath(p))); probs = [x for x in probs if x[0] == os.path.basename(p)]; n = 1
        else: n, probs = check(p)
        total += n; bad += len(probs)
        for f, why in probs: print('%s: %s: %s' % (os.path.basename(os.path.normpath(p)), f, why))
    print('radars: %d checked, %d problems' % (total, bad))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
