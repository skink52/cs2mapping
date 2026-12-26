"""Which files in the addon's GAME folder does nothing use? Lists them, moves them to a store and puts them back. Never deletes; never touches the content folder.
usage: python tools/prune_game.py [--map <vmap>] [--also <file> ...]   only look: out/prune/plan.json + report (safe while CS2 is open)
       python tools/prune_game.py --move <store folder>     after a map build, CS2 closed: copy, compare (SHA-256), then remove from the game folder; <store>/restore.json
       python tools/prune_game.py --restore <store folder> [name part]   put everything (or what holds that text in its path) back
       python tools/prune_game.py --check <store folder>     after a look in CS2: which moved files are in the game folder again? CS2 with the tools compiles a file it misses
                                                             by itself, without a word: a file that is back was wanted by something. Also what is asked for and missing
Follows every resource path from the roots (map and skybox source, packed maps, script, HUD, sound events, weapons.vdata, what --also names) through the compiled files.
Kept without being found: whatever lies in a place the engine reads by itself, whatever has the path of a file of CS2's own (it replaces that one), names a script or data file holds.
Never on the list: the radar (CS2 finds it by the map's name, no file names it: Monsoon lost its own that way), map icon, loading pictures, overview, HUD layout and styles, sound events, scripts, maps.
Then a second look that shares nothing with the first: is an unused file's path or bare name in any root or any used file? Method from the Monsoon session's closure.py (26 Dec 2026).
AI-generated (Claude) for skink52. Level: computed; proof is a CS2 console without missing resources after the move."""
import argparse, collections, glob, hashlib, json, os, pickle, re, shutil, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); A = 'mg_trenchwarfare'
CS = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'; G, C = ('%s\\%s\\csgo_addons\\%s' % (CS, d, A) for d in ('game', 'content')); OUT = os.path.join(PROJ, 'out', 'prune')
GENERIC = {'sounds', 'weapons', 'players', 'stock', 'mine', 'ground', 'custom_game', 'models', 'materials', 'particles', 'images'}      # folder names that say nothing about a file in them
EXT = 'vmat vtex vmdl vsnd vpcf vsndevts vsndstck vpost vjs vts vxml vcss vsvg vdata vseq vagrp vanim vnmskel vnmclip vnmgraph vphys vmesh vmorf vsurf vrman vmap vwrld'.split()
SRC = {'xml': 'vxml', 'css': 'vcss', 'js': 'vjs', 'svg': 'vsvg', 'wav': 'vsnd', 'mp3': 'vsnd'}; PIC = ('png', 'tga', 'jpg', 'psd')
RX = re.compile(rb'(?<![\w/])((?:[A-Za-z0-9_\-.{}]+[/\\])+[A-Za-z0-9_\-. ]+?)\.(' + '|'.join(EXT).encode() + rb'|png|tga|jpg|psd|wav|mp3|xml|css|js|svg)(?:_c)?(?![A-Za-z0-9])')
PLACE = ('maps/', 'soundevents/', 'scripts/', 'postprocess/', 'lighting/', 'panorama/images/map_icons/', 'panorama/images/overheadmaps/', 'panorama/layout/', 'panorama/styles/', 'resource/')
DEV = ('_vrad3/', '_bakeresourcecache/', '_iconcache/', 'screenshots/', 'tools_asset_info.bin', 'tools_thumbnail_cache.sqlite3')      # the tools' own scratch and caches: made again when needed
rd = lambda p: open(p, 'rb').read()


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def plan(vmap, also=()):
    have = {}
    for r, _, fs in os.walk(G):
        for f in fs: p = os.path.join(r, f); have[os.path.relpath(p, G).replace('\\', '/')] = os.path.getsize(p)
    comp = {k[:-2].lower(): k for k in have if k.endswith('_c')}; panel = collections.defaultdict(list)
    for k in comp:
        if k.startswith('panorama/images/'): panel[re.sub(r'_(png|tga|jpg|psd|svg)\.(vtex|vsvg)$', '', k)].append(k)

    def refs(data):
        s = set()
        for a, e in set(RX.findall(data)):
            a = a.decode('latin1').replace('\\', '/').lower().lstrip('/'); e = e.decode().lower()
            s.add(a + '.' + SRC.get(e, e)); a = re.sub(r'^.*?(?=(?:materials|models|sounds|particles|panorama|soundevents|scripts|maps|postprocess)/)', '', a, count=1); s.add(a + '.' + SRC.get(e, e))
            if 'images/' in a: b = 'panorama/images/' + a.split('images/', 1)[1]; s.update(panel.get(b, []) + panel.get(re.sub(r'_(png|tga|jpg|psd|svg)$', '', b), []))
            if e in PIC and a.startswith('materials/'): s.add(a + '.vtex')
        return s
    seen, todo, why = set(), [], {}

    def add(names, by):
        for n in names:
            if n in comp and n not in seen: seen.add(n); why[n] = by; todo.append(n)

    def follow():
        while todo: n = todo.pop(); add(refs(rd(os.path.join(G, comp[n]))), n)
    roots = [vmap, C + '/maps/%s.vmap' % A, C + '/maps/%s_3dskybox.vmap' % A, G + '/maps/%s.vpk' % A, G + '/maps/%s_3dskybox.vpk' % A, PROJ + '/src/%s.js' % A]
    for r, ds, fs in os.walk(C):
        ds[:] = [d for d in ds if d.lower() not in ('backups', 'content_examples')]; roots += [os.path.join(r, f) for f in fs if f.endswith(('.js', '.xml', '.css', '.vsndevts', '.vdata', '.vpost'))]
    roots += [f for q in also for f in glob.glob(q)]; big, text = [], b''
    for p in dict.fromkeys(os.path.normpath(x) for x in roots if x):
        if not os.path.isfile(p): print('no root', p); continue
        d = rd(p); s = refs(d); add(s, 'ROOT ' + os.path.basename(p)); print('root %-44s %4d MB, names %d files here' % (os.path.basename(p), len(d) >> 20, sum(n in comp for n in s)), flush=True); big.append((os.path.basename(p), d.lower()))
        if p.endswith(('.js', '.vdata', '.vsndevts', '.xml', '.css', '.json', '.jsonc')): text += d.lower()
    add([k for k in comp if k.startswith(PLACE)], 'PLACE the engine reads by itself'); stock = pickle.load(open(os.path.join(PROJ, 'out', 'review', 'cache', 'pak01_index.pkl'), 'rb'))
    follow(); over = [k for k in comp if k not in seen and k + '_c' in stock]; add(over, "REPLACES a file of CS2's own"); follow()

    def soft(k):
        b = re.sub(r'_(png|tga|jpg|psd)$', '', os.path.basename(k).rsplit('.', 1)[0]); par = k.split('/')[-2] if '/' in k else ''
        return any(re.search(rb'[\'"/]' + re.escape(x.encode()) + rb'[\'"/.]', text) for x in {b, par} - GENERIC if len(x) > 3)
    maybe = [k for k in comp if k not in seen and not k.endswith('.vtex') and soft(k)]; add(maybe, 'NAME in a script or data file'); follow()
    un = sorted(k for k in comp if k not in seen)
    # second look: nothing of the above is used but the list itself
    hit = collections.defaultdict(set); W = rb'[a-z0-9_]'
    names = {k: (k if k.endswith(('.vtex', '.vmat')) else os.path.basename(k).rsplit('.', 1)[0]).encode() for k in un}
    pool = big + [(k, rd(os.path.join(G, comp[k])).lower()) for k in seen]
    full = collections.defaultdict(list); [full[k.encode()].append(k) for k in un]
    rx = re.compile(rb'[a-z0-9_\-./ ()+@]+\.(?:' + '|'.join(EXT).encode() + rb')')
    for n, d in pool:
        for m in set(rx.findall(d.replace(b'\\', b'/'))):
            for k in full.get(m, []): hit[k].add(n)
    toks = {}
    for k, b in names.items(): toks.setdefault(b, []).append(k)
    for n, d in big:
        if n.endswith('.vpk'): continue
        found = set(re.findall(rb'[a-z0-9_\-]{3,}', d))
        for b, ks in toks.items():
            if b in found: [hit[k].add(n + ' (bare name)') for k in ks]
    odd = sorted(k for k in un if not re.fullmatch(r'[a-z0-9_\-./]+', k)); back = sorted(set(hit) | set(odd)); add(back, 'SECOND LOOK: name found'); follow(); un = sorted(k for k in comp if k not in seen)
    dev = sorted(k for k in have if k.startswith(DEV)); rest = {k: v for k, v in have.items() if not k.endswith('_c') and k not in dev}; mb = lambda ks: sum(have[k] for k in ks) / 2 ** 20
    U = [comp[k] for k in un if not comp[k].startswith(DEV)]
    o = ['game folder: %d files, %.1f MB' % (len(have), mb(have)), 'players get (without the tools\' own files): %d files, %.1f MB -> %d files, %.1f MB' % (len(have) - len(dev), mb(have) - mb(dev), len(have) - len(dev) - len(U), mb(have) - mb(dev) - mb(U)),
         "tools' own files: %d, %.1f MB" % (len(dev), mb(dev)), 'nothing uses: %d files, %.1f MB' % (len(U), mb(U))]
    gr = collections.defaultdict(list); [gr['/'.join(k.split('/')[:4])].append(k) for k in U]
    o += ['  %8.2f MB %4d  %s' % (mb(v), len(v), g) for g, v in sorted(gr.items(), key=lambda x: -mb(x[1]))]
    for t, ks in (("kept, replaces a file of CS2's own", over), ('kept, only a name in a script or data file', maybe), ('kept, found by the second look', back)):
        o.append('%s: %d files, %.1f MB' % (t, len(ks), mb(comp[k] for k in ks))); o += ['  %8.2f MB  %s%s' % (have[comp[k]] / 2 ** 20, k, '   <- ' + ', '.join(sorted(hit[k])[:2]) if k in hit else '') for k in sorted(ks, key=lambda x: -have[comp[x]])[:60]]
    o += ['other files that stay:'] + ['  %8.2f MB  %s' % (v / 2 ** 20, k) for k, v in sorted(rest.items(), key=lambda x: -x[1])[:30]]
    os.makedirs(OUT, exist_ok=True); open(os.path.join(OUT, 'report.txt'), 'w', encoding='utf-8').write('\n'.join(o) + '\n'); print('\n'.join(o))
    json.dump(dict(made=time.strftime('%Y-%m-%d %H:%M:%S'), unused=U, dev=dev, why=why, sizes=have), open(os.path.join(OUT, 'plan.json'), 'w')); return U, dev


def vpk(p, data=False):
    """{path: bytes (data=True) or None} of a package's directory file; data only for what lies in that file itself, as in a map's package"""
    d = rd(p); ver, tree = struct.unpack_from('<II', d, 4); o = 12 if ver == 1 else 28; base = o + tree; out = {}

    def z():
        nonlocal o
        e = d.index(b'\0', o); t = d[o:e].decode('latin1'); o = e + 1; return t
    while True:
        ext = z()
        if not ext: return out
        while True:
            path = z()
            if not path: break
            while True:
                name = z()
                if not name: break
                _, pre, arc, off, n = struct.unpack_from('<IHHII', d, o); o += 18 + pre; k = ('' if path == ' ' else path + '/') + name + ('.' + ext if ext != ' ' else '')
                out[k.lower()] = d[o - pre:o] + d[base + off:base + off + n] if data and arc == 0x7fff else None


def table(d):
    """the exact list of other resources in a compiled file (its RERL block)"""
    if len(d) < 16: return []
    off, n = struct.unpack_from('<II', d, 8); o = 8 + off; out = []
    if n > 64: return []
    for _ in range(n):
        rel, size = struct.unpack_from('<II', d, o + 4); b = o + 4 + rel
        if d[o:o + 4] == b'RERL' and size:
            eo, c = struct.unpack_from('<II', d, b)
            for j in range(c): q = b + eo + 16 * j + 8; a = q + struct.unpack_from('<Q', d, q)[0]; out.append(d[a:d.index(b'\0', a)].decode('latin1').replace('\\', '/').lower())
        o += 12
    return out


def missing(gone=()):
    """the search the other way round: what is asked for and neither in the game folder (gone: taken as moved already) nor in CS2's own packages. -> {path: who asks}"""
    gone = {k.lower() for k in gone}; have = {os.path.relpath(os.path.join(r, f), G).replace('\\', '/').lower() for r, _, fs in os.walk(G) for f in fs} - gone; maps = {}
    for f in glob.glob(G + '/maps/*.vpk'): maps.update(vpk(f, True))
    stock = set().union(*(vpk(f) for f in glob.glob(CS + '/game/*/pak01_dir.vpk'))); flat = lambda k: re.sub(r'_(png|tga|jpg|psd|svg|vtex)$', '', re.sub(r'\.[a-z0-9]+$', '', re.sub(r'_c$', '', k)))
    ok = have | set(maps) | stock; pics = {flat(k) for k in ok if k.startswith('panorama/images/')}; ask = collections.defaultdict(set)
    for k in have:
        if k.endswith('_c') and not k.startswith(DEV): [ask[x].add(k) for x in table(rd(os.path.join(G, k)))]
    for k, d in maps.items():
        if k.endswith('_c') and d: [ask[x].add('map package: ' + k) for x in table(d)]
    for x in ('overheadmaps/%s_radar.vtex', 'map_icons/map_icon_%s.vsvg', 'map_icons/screenshots/1080p/%s.png'): ask['panorama/images/' + x % A].add('CS2, by the name of the map')
    n = len(ask); src = [C + '/maps/%s.vmap' % A, C + '/maps/%s_3dskybox.vmap' % A]
    for r, ds, fs in os.walk(C): ds[:] = [d for d in ds if d.lower() not in ('backups', 'content_examples')]; src += [os.path.join(r, f) for f in fs if f.endswith(('.js', '.xml', '.css', '.vsndevts', '.vdata'))]
    for p in src:
        for a, e in set(RX.findall(rd(p))):
            a = a.decode('latin1').replace('\\', '/').lower().lstrip('/'); e = e.decode().lower()
            if ' ' in a or a.startswith('src/') or a + '.' + SRC.get(e, e) + '_c' in ok: continue        # a comment, or there under its full path (CS2's guns: weapons/models/...)
            a = re.sub(r'^.*?(?=(?:materials|models|sounds|particles|panorama|soundevents|scripts)/)', '', a, count=1)
            if a.startswith('images/') or '}/' in a and not a.startswith('panorama'): a = 'panorama/' + ('images/' if 'images}/' in a else '') + a.split('}/')[-1]
            ask[a + '.' + SRC.get(e, e)].add(os.path.basename(p))
    bad = {k: sorted(w) for k, w in ask.items() if not k.startswith(DEV) and (flat(k) not in pics if k.startswith('panorama/images/') else k + '_c' not in ok)}
    print('asked for: %d names (%d of them from exact tables); in no place: %d' % (len(ask), n, len(bad))); [print('  %-90s <- %s' % (k, ', '.join(w[:2]))) for k, w in sorted(bad.items())]; return bad


def closed():
    import psutil
    b = set()
    for p in psutil.process_iter(['name', 'cmdline']):
        n, c = (p.info['name'] or '').lower(), ' '.join(p.info['cmdline'] or []).lower()
        if n in ('resourcecompiler.exe', 'vrad3.exe', 'hammer.exe') or n == 'cs2.exe' and (not c or '-tools' in c or A in c): b.add(n)      # the normal game may run: it opens nothing of an addon that is only on this PC
    b = sorted(b)
    if b: sys.exit('prune_game: %s is running: nothing moved' % ', '.join(b))


def move(store, files):
    closed(); store = os.path.abspath(store); man = os.path.join(store, 'restore.json')
    if os.path.exists(store) and os.listdir(store): sys.exit('prune_game: %s is not empty: nothing moved' % store)
    os.makedirs(store, exist_ok=True); L = []
    for k in files:
        s, d = os.path.join(G, k), os.path.join(store, k); os.makedirs(os.path.dirname(d), exist_ok=True); h = sha(s); shutil.copy2(s, d)
        if sha(d) != h: sys.exit('prune_game: %s is not equal after the copy: nothing removed yet' % k)
        L.append([k, os.path.getsize(s), h])
    json.dump(dict(game=G, files=L), open(man, 'w', encoding='utf-8'), indent=0); closed()
    for k, _, _ in L: os.remove(os.path.join(G, k))
    for d in sorted({os.path.dirname(os.path.join(G, k)) for k in files}, key=len, reverse=True):
        while d != G and os.path.isdir(d) and not os.listdir(d): os.rmdir(d); d = os.path.dirname(d)
    print('moved %d files, %.1f MB -> %s' % (len(L), sum(x[1] for x in L) / 2 ** 20, store))


def restore(store, part):
    n = 0
    for k, _, h in json.load(open(os.path.join(store, 'restore.json'), encoding='utf-8'))['files']:
        s, d = os.path.join(store, k), os.path.join(G, k)
        if part and part.lower() not in k.lower(): continue
        if os.path.exists(d): print('there already, left alone:', k); continue
        os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(s, d); n += 1
        if sha(d) != h: sys.exit('prune_game: %s is not equal after the copy' % k)
    print('put back', n, 'files; the store keeps its copies')


def check(store):
    L = json.load(open(os.path.join(store, 'restore.json'), encoding='utf-8'))['files']; b = [k for k, _, _ in L if os.path.exists(os.path.join(G, k)) and not k.startswith(DEV)]
    print('%d of %d moved files are back in the game folder' % (len(b), len(L))); [print(' ', k) for k in b]; missing()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--map', help='one more map source to follow, e.g. the next build: out/step9/chain/9w_mine.vmap'); ap.add_argument('--also', nargs='+', default=[], help='more files whose names count: the list of guns a server plugin asks for'); ap.add_argument('--move', metavar='STORE'); ap.add_argument('--restore', nargs='+', metavar=('STORE', 'PART')); ap.add_argument('--check', metavar='STORE'); a = ap.parse_args()
    if a.check: check(a.check)
    elif a.restore: restore(a.restore[0], a.restore[1] if len(a.restore) > 1 else '')
    else:
        if a.move: closed()
        U, dev = plan(a.map, a.also); need = missing(U + dev); lost = sorted(k for k in U + dev if k.lower()[:-2] in need or any(k.lower().startswith(re.sub(r'\.[a-z0-9]+$', '', x)) and k.lower().startswith('panorama/') for x in need))
        if lost: sys.exit('prune_game: asked for, but on the list to move: %s. Nothing moved' % ', '.join(lost[:9]))
        if a.move: move(a.move, U + dev)
