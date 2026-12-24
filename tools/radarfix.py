"""Makes the radars of installed addons lossless: finds every radar .vtex, corrects it (radarvtex.py), compiles only that file and proves
the result by decoding the .vtex_c and comparing it with the source picture, pixel by pixel, alpha included. Dry run by default.

  python radarfix.py [--addons <content/csgo_addons>] [--only mg_x,mg_y]                      what it would do; writes nothing
  python radarfix.py --apply --backup <folder> [--only ...] [--log <file>]                    do it
  python radarfix.py --verify [--only ...]                                                    only compare the compiled radars with their pictures

An addon whose radar is right already and whose compiled file is identical to its picture is left alone, so a second run does nothing.
A radar .psd that only the HUD css names (the compiler makes DXT5 of it) becomes <map>_radar_psd.png + .vtex with the same pixels, and the
css names that .vtex instead: the compiled css then holds the same address as before. The .psd stays where it is; a .psd nothing uses is
left alone. Before a change every file is copied to <backup>/<addon>/<its path> (an existing backup is never replaced).
Skipped and reported: an addon that a running cs2.exe, Hammer or resourcecompiler names on its command line. --apply stops when a light
bake (vrad3.exe) runs. A radar that does not come out identical gets its old files back.
Workshop items change only with their next upload. Exit 1 when a radar is not lossless at the end, 2 when nothing could be done.
Reads the pictures with Pillow. Needs CS2's resourcecompiler for --apply. AI-generated code.
"""
import argparse, glob, os, re, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import radarvtex as R, rcompile, vtexc

HIDE = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)


def processes():
    """[(name, command line)] of the running programs that can hold an addon"""
    cmd = "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(cs2|hammer|vrad3|resourcecompiler)' } | ForEach-Object { $_.Name + '|' + $_.CommandLine }"
    p = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True, errors='replace', creationflags=HIDE)
    return [tuple(x.split('|', 1)) for x in p.stdout.splitlines() if '|' in x]


def busy(addon, procs):
    """why this addon must be left alone now, or None. A game or Hammer that names no addon at all blocks every one."""
    for name, line in procs:
        if re.search(r'(?<![\w-])%s(?![\w-])' % re.escape(addon), line or '', re.I): return '%s has it open' % name
        if name.lower().startswith(('cs2', 'hammer')) and '-dedicated' not in line and not re.search(r'-addon\s', line or ''): return '%s is running and names no addon' % name
    return None


def pixels(path):
    """(h, w, 4) uint8 of the source picture as the compiler reads it"""
    return np.asarray(Image.open(path).convert('RGBA'))


def compare(vtex_c, picture):
    """(identical, sentence)"""
    if not os.path.exists(vtex_c): return False, 'not compiled'
    with open(vtex_c, 'rb') as f: d = f.read()
    a = pixels(picture); b = vtexc.decode(d, 1 << 20, True)
    if b is None: return False, 'format not readable'
    if b.shape[2] == 3: b = np.dstack([b, np.full(b.shape[:2], 255, np.uint8)])       # YCoCg DXT5: vtexc gives the colours only
    if b.shape != a.shape: return False, 'compiled at %dx%d, picture %dx%d' % (b.shape[1], b.shape[0], a.shape[1], a.shape[0])
    df = np.abs(a.astype(np.int16) - b)
    if not df.any(): return True, 'identical'
    seen = np.abs(a[..., :3] * (a[..., 3:] / 255.0) - b[..., :3] * (b[..., 3:] / 255.0))                # colour under alpha 0 is not seen
    return False, 'differs in %.1f%% of the pixels, what is seen by up to %d of 255' % (100.0 * df.any(-1).mean(), round(float(seen.max())))


def header(vtex_c):
    """'1024x1024 BC7, 1 mip, 0.23 MB' of a compiled texture"""
    if not os.path.exists(vtex_c): return 'not compiled'
    with open(vtex_c, 'rb') as f: d = f.read()
    bo, bc = struct.unpack_from('<II', d, 8)
    for k in range(bc):
        p = 8 + bo + k * 12
        if d[p:p + 4] == b'DATA':
            o = p + 4 + struct.unpack_from('<I', d, p + 4)[0]; w, h, _, fmt, mips = struct.unpack_from('<HHHBB', d, o + 20)
            name = {1: 'DXT1', 2: 'DXT5', 4: 'RGBA8888', 16: 'PNG_RGBA8888', 18: 'PNG_DXT5', 20: 'BC7', 28: 'BGRA8888'}.get(fmt, 'format %d' % fmt)
            return '%dx%d %s, %d mip%s, %.2f MB' % (w, h, name, mips, '' if mips == 1 else 's', len(d) / 1e6)
    return 'no DATA block'


def corrected(t, size):
    """the .vtex text with only the values that cost quality changed; every other byte stays"""
    t = re.sub(r'("m_outputFormat"\s+"string"\s+")([^"]*)"', lambda m: m.group(1) + (m.group(2) if m.group(2) in R.LOSSLESS else R.FORMAT) + '"', t)
    t = re.sub(r'("m_nOutputMaxDimension"\s+"int"\s+")(\d+)"', lambda m: m.group(1) + (m.group(2) if int(m.group(2)) >= size or m.group(2) == '0' and size <= 2048 else str(size)) + '"', t)
    t = re.sub(r'("m_bNoLod"\s+"bool"\s+")0"', r'\g<1>1"', t)
    t = re.sub(r'("m_algorithm"\s+"string"\s+")(?!None")[^"]+"', r'\g<1>"', t)
    return re.sub(r'("m_(?:output)?[cC]olorSpace"\s+"string"\s+")[^"]*"', r'\g<1>srgb"', t)


def radars(content):
    """[(vtex name, picture name, text or None)] of one addon: its radar .vtex files, and (text None) the radar .psd files with none"""
    d = os.path.join(content, R.DIR); names = sorted(os.listdir(d)); low = {x.lower(): x for x in names}; out = []; used = set()
    for f in names:
        if not f.lower().endswith('.vtex'): continue
        with open(os.path.join(d, f), 'rb') as h: t = h.read().decode('utf-8', 'replace')
        src = [low.get(s.replace('\\', '/').split('/')[-1].lower()) for s in re.findall(r'"m_fileName"\s+"\w+"\s+"([^"]*)"', t)]
        used |= {s for s in src if s}; out.append((f, src[0] if len(src) == 1 else None, t))
    for f in names:
        if re.search(r'_radar\.psd$', f, re.I) and f not in used and (f[:-4] + '_psd.vtex').lower() not in low: out.append((f[:-4] + '_psd.vtex', f, None))
    return out


def css_naming(content, psd):
    """the css files of an addon that name this radar .psd"""
    out = []
    for p in glob.glob(os.path.join(content, 'panorama', 'styles', '**', '*.css'), recursive=True):
        with open(p, 'rb') as f: hit = ('overheadmaps/' + psd).encode() in f.read()
        if hit: out.append(p)
    return out


def write(path, data):
    """through a temporary name, so nothing half-written is ever under the real one; data None: the file goes"""
    if data is None:
        if os.path.exists(path): os.remove(path)
        return
    with open(path + '.tmp', 'wb') as f: f.write(data)
    os.replace(path + '.tmp', path)


def read(path):
    if not os.path.exists(path): return None
    with open(path, 'rb') as f: return f.read()


def compile_one(path, log):
    argv = [rcompile.compiler_path(), '-threads', '4', '-nop4', '-fshallow', '-i', rcompile._real(path)]
    p = subprocess.run(argv, cwd=os.path.dirname(os.path.abspath(log)), capture_output=True, text=True, errors='replace', timeout=600, creationflags=HIDE)
    with open(log, 'a', encoding='utf-8') as f: f.write('\n### %s -> %d\n%s%s' % (path, p.returncode, p.stdout, p.stderr))
    return p.returncode


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--addons', default=os.path.join(rcompile.cs2_root(), 'content', 'csgo_addons')); ap.add_argument('--only', default='')
    ap.add_argument('--apply', action='store_true'); ap.add_argument('--verify', action='store_true')
    ap.add_argument('--backup'); ap.add_argument('--log')
    a = ap.parse_args(argv)
    if a.apply and not a.backup: ap.error('--apply needs --backup <folder>')
    game = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(a.addons))), 'game', 'csgo_addons')
    only = [x for x in a.only.split(',') if x]; procs = processes() if a.apply else []
    if any(n.lower().startswith('vrad3') for n, _ in procs): print('a light bake is running: nothing done'); return 2
    if a.apply: os.makedirs(a.backup, exist_ok=True); log = a.log or os.path.join(a.backup, 'compile.log')
    n = done = bad = skipped = 0
    for d in sorted(glob.glob(os.path.join(a.addons, '*', *R.DIR.split('/')))):
        addon = os.path.relpath(d, a.addons).replace('\\', '/').split('/')[0]
        if only and addon not in only: continue
        why = busy(addon, processes()) if a.apply else None
        if why: print('%-28s SKIPPED: %s' % (addon, why)); skipped += 1; continue
        content = os.path.join(a.addons, addon); built = os.path.join(game, addon)
        for vt, pic, t in radars(content):
            vp = os.path.join(d, vt); cp = os.path.join(built, *R.DIR.split('/'), vt + '_c'); tag = '%-28s %-44s' % (addon, vt); n += 1
            css = css_naming(content, pic) if t is None else []
            if t is None and not css and not os.path.exists(cp): print(tag, 'left alone: nothing uses %s' % pic); continue
            if not pic: print(tag, 'LEFT: its picture is not there (or more than one)'); bad += 1; continue
            src = os.path.join(d, pic); png = vp[:-5] + '.png'; size = max(R.size_of(src)); same, how = compare(cp, src); was = header(cp)
            new = R.text('%s/%s' % (R.DIR, os.path.basename(png)), size) if t is None else corrected(t, size)
            left = R.problems(new, size)
            if t is None and os.path.exists(png): left.append('%s is there already' % os.path.basename(png))
            if left: print(tag, 'LEFT: %s' % '; '.join(left)); bad += 1; continue
            if new == t and (same or how == 'not compiled'): print(tag, 'fine: %s%s' % (was, ', identical' if same else ' (source only)')); continue
            what = 'write a .png and a .vtex, %d css' % len(css) if t is None else 'correct the .vtex' if new != t else 'compile again'
            if not a.apply:
                print(tag, '%s (now %s, %s)' % ('not lossless' if a.verify else 'would ' + what, was, how)); bad += a.verify; continue
            game_css = [os.path.join(built, os.path.relpath(c, content))[:-4] + '.vcss_c' for c in css]
            old = {p: read(p) for p in [vp, cp] + ([png] if t is None else []) + css + game_css}
            for p, data in old.items():
                k = os.path.join(a.backup, addon, 'content' if p.startswith(content) else 'game', os.path.relpath(p, content if p.startswith(content) else built))
                if data is not None and not os.path.exists(k): os.makedirs(os.path.dirname(k), exist_ok=True); shutil.copy2(p, k)
            if t is None: Image.fromarray(pixels(src)).convert('RGB').save(png + '.tmp', 'PNG'); os.replace(png + '.tmp', png)
            if new != t: write(vp, new.encode('utf-8'))
            code = compile_one(vp, log); same, how = compare(cp, src)
            for c, g in zip(css, game_css):                                      # last, as a map build does: it must not write its own radar
                if not same: break
                write(c, old[c].replace(('overheadmaps/' + pic).encode(), ('overheadmaps/' + vt).encode())); code = compile_one(c, log)
                same, how = compare(cp, src); vt_ref = ('overheadmaps/' + vt).encode()
                if same and not (vt_ref in (read(g) or b'') and vt_ref in (old[g] or vt_ref)): same, how = False, '%s does not name the radar' % os.path.basename(g)
            if same: done += 1; print(tag, 'OK %s%s: %s -> %s' % (how, ' (also after %s)' % os.path.basename(css[0]) if css else '', was, header(cp)), flush=True); continue
            bad += 1; print(tag, 'FAILED (compiler exit %d): %s; the old files are back' % (code, how), flush=True)
            for p, data in old.items(): write(p, data)
    print('%d radars, %d made lossless, %d addons skipped, %d not lossless' % (n, done, skipped, bad))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
