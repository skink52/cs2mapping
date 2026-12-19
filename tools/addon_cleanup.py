"""Free C: space in the CS2 addon folders by archiving regenerable or backup files to F: before removing them (16 Dec 2026;
the archives were on E: until the offload store moved to F:\\CS2Offload on 19 Dec 2026).

usage:
  python addon_cleanup.py plan                    list what each category would take (no changes)
  python addon_cleanup.py run <category>          archive to F:\\CS2Offload\\addon_cleanup_<date>\\<category>.7z, test it, then delete originals
  python addon_cleanup.py restore <category>      7z x the archive back over the CS2 install (paths are stored relative to it)

categories:
  vrad3   game\\csgo_addons\\<addon>\\**\\_vrad3 folders (lightmap bake intermediates; the baked lightmaps are in maps\\<map>.vpk;
          worst case: a full lighting rebake of that map)
  bak     *.bak* files in content\\ and game\\csgo_addons\\<addon> (vmap/vpk backups written by the port tools)
  thumbs  tools_thumbnail_cache.sqlite3(-wal/-shm) in game addons (asset browser cache; deleted without an archive)

Skipped: any addon with a content file modified since SKIP_SINCE (the user asked to leave maps edited in the last 2 days alone),
junctions (prefabs+backups -> F:), and the 'backups' folders that deploy scripts write. Never deletes through a reparse point.
Moving game\\csgo_addons\\vpks to F: is a separate robocopy + mklink /J step (see docs/porting/setup.md "Offloaded to F:").
"""
import os, subprocess, sys, time, re

ROOT = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
SEVENZIP = r'C:\Program Files\7-Zip\7z.exe'
OUTDIR = r'F:\CS2Offload\addon_cleanup_20261216'
SKIP_SINCE = time.mktime((2026, 12, 14, 0, 0, 0, 0, 0, -1))
BAK = re.compile(r'\.bak', re.I)
THUMB = ('tools_thumbnail_cache.sqlite3', 'tools_thumbnail_cache.sqlite3-wal', 'tools_thumbnail_cache.sqlite3-shm')


def addons():
    croot = os.path.join(ROOT, 'content', 'csgo_addons')
    keep, skip = [], []
    for e in sorted(os.scandir(croot), key=lambda e: e.name.lower()):
        if not e.is_dir(follow_symlinks=False) or e.is_junction():
            continue
        newest = 0
        for dp, dn, fn in os.walk(e.path):
            for f in fn:
                newest = max(newest, os.stat(os.path.join(dp, f)).st_mtime)
        (skip if newest >= SKIP_SINCE else keep).append(e.name)
    gl = os.path.join(ROOT, 'game', 'csgo_addons')
    for e in os.scandir(gl):   # game-only addons: judge by content absence = no recent edit possible; skip 'vpks' (separate step)
        if e.is_dir(follow_symlinks=False) and not e.is_junction() and e.name not in keep and e.name not in skip and e.name != 'vpks':
            keep.append(e.name)
    return keep, skip


def walk(top):
    """os.walk that never enters a reparse point (junction/symlink)."""
    for dp, dn, fn in os.walk(top):
        dn[:] = [d for d in dn if not os.path.islink(os.path.join(dp, d)) and not os.path.isjunction(os.path.join(dp, d)) and d != 'backups']
        yield dp, dn, fn


def collect(cat, keep):
    files = []
    for a in keep:
        for side in ('content', 'game'):
            top = os.path.join(ROOT, side, 'csgo_addons', a)
            if not os.path.isdir(top) or os.path.isjunction(top):
                continue
            for dp, dn, fn in walk(top):
                if cat == 'vrad3':
                    if side == 'game' and (os.sep + '_vrad3' + os.sep) in dp + os.sep:
                        files += [os.path.join(dp, f) for f in fn]
                elif cat == 'bak':
                    files += [os.path.join(dp, f) for f in fn if BAK.search(f)]
                elif cat == 'thumbs':
                    files += [os.path.join(dp, f) for f in fn if f.lower() in THUMB and side == 'game']
    return files


def gb(files):
    return sum(os.path.getsize(f) for f in files) / 1024 ** 3


def safe(p):
    real = os.path.realpath(p)
    return os.path.normcase(real) == os.path.normcase(os.path.abspath(p)) and os.path.normcase(real).startswith(os.path.normcase(ROOT))


def remove(files):
    dirs = set()
    for i, f in enumerate(files, 1):
        if not safe(f):
            sys.exit('refusing: %s resolves outside the install or through a link' % f)
        os.remove(f)
        dirs.add(os.path.dirname(f))
        if i % 2000 == 0:
            print('deleted %d/%d' % (i, len(files)), flush=True)
    for d in sorted(dirs, key=len, reverse=True):   # drop emptied _vrad3 trees
        while os.path.basename(d) != 'csgo_addons' and safe(d):
            try: os.rmdir(d)
            except OSError: break
            d = os.path.dirname(d)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    keep, skip = addons()
    if cmd == 'plan':
        print('skipped (content edited since 14 Dec): %s' % ', '.join(skip))
        for c in ('vrad3', 'bak', 'thumbs'):
            fs = collect(c, keep)
            print('%-7s %6d files %7.2f GiB' % (c, len(fs), gb(fs)))
        return
    cat = sys.argv[2]
    arc = os.path.join(OUTDIR, cat + '.7z')
    if cmd == 'restore':
        subprocess.check_call([SEVENZIP, 'x', arc, '-o' + ROOT, '-aos', '-bsp1'])
        return
    files = collect(cat, keep)
    print('%s: %d files, %.2f GiB from %d addons (skipping %d recently edited)' % (cat, len(files), gb(files), len(keep), len(skip)), flush=True)
    if not files:
        return
    if cat != 'thumbs':
        os.makedirs(OUTDIR, exist_ok=True)
        rel = [os.path.relpath(x, ROOT) for x in files]
        if not os.path.exists(arc):
            lst = os.path.join(OUTDIR, cat + '_files.txt')
            with open(lst, 'w', encoding='utf-8') as f:
                f.write('\n'.join(rel))
            subprocess.check_call([SEVENZIP, 'a', arc, '@' + lst, '-mx3', '-mmt=on', '-bsp1', '-scsUTF-8'], cwd=ROOT)
        else:
            print('archive exists, checking it holds these files: ' + arc, flush=True)
        subprocess.check_call([SEVENZIP, 't', arc, '-bsp1'])
        out = subprocess.run([SEVENZIP, 'l', '-ba', '-slt', arc], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
        held, path = set(), None
        for l in out.splitlines():
            if l.startswith('Path = '): path = l[7:].strip()
            elif l.startswith('Attributes = ') and 'D' not in l[13:] and path: held.add(os.path.normcase(path))
        missing = [r for r in rel if os.path.normcase(r) not in held]
        if missing:
            sys.exit('archive is missing %d of %d files (first: %s): originals kept' % (len(missing), len(rel), missing[0]))
        n = len(rel)
        print('archive OK: %d files, %.2f GiB on F:' % (n, os.path.getsize(arc) / 1024 ** 3), flush=True)
    remove(files)
    print('removed %d files' % len(files), flush=True)


if __name__ == '__main__':
    main()
