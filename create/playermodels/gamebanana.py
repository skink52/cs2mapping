"""GameBanana player models (CS:GO "Server-Side Players", category 7395): list them, then download and extract the picked ones.

usage: python -I gamebanana.py list <out.json> [--category 7395] [--pages 30]     public API only, nothing downloaded
       python -I gamebanana.py get <list.json> <extract root> --ids a,b [--max-mb 250]

list  name, author, page, downloads, likes, content ratings (nudity etc.), each file's name, size, md5 and description.
get   the file(s) of the picked mods into <extract root>/gb<id>/: archives are unpacked with 7-Zip into a new empty folder, and only
      .mdl .vvd .vtx .phy .vmt .vtf and .txt files are kept (no scripts or programs: nothing from an archive is ever run).
      A file whose md5 doesn't match the API's is dropped.
"""
import bz2, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request
API = 'https://gamebanana.com/apiv11'
UA = {'User-Agent': 'Mozilla/5.0'}
SEVENZIP = r'C:\Program Files\7-Zip\7z.exe'
KEEP = ('.mdl', '.vvd', '.vtx', '.phy', '.vmt', '.vtf', '.txt')
if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r: return json.load(r)
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(5 * (k + 1))


def cmd_list(out, cat, pages):
    items, page = {}, 1
    while page <= pages:
        d = get('%s/Mod/Index?_nPerpage=50&_aFilters%%5BGeneric_Category%%5D=%d&_sSort=Generic_MostDownloaded&_nPage=%d' % (API, cat, page))
        for r in d['_aRecords']: items[r['_idRow']] = r
        print('page %d: %d of %s' % (page, len(items), d['_aMetadata'].get('_nRecordCount')), flush=True)
        if d['_aMetadata'].get('_bIsComplete') or not d['_aRecords']: break
        page += 1; time.sleep(1)
    res = []
    for n, (i, r) in enumerate(items.items(), 1):
        try: p = get('%s/Mod/%d/ProfilePage' % (API, i))
        except Exception as e: print('  %d: %s' % (i, e)); continue
        res.append({'id': i, 'title': p.get('_sName'), 'author': (p.get('_aSubmitter') or {}).get('_sName', ''), 'url': p.get('_sProfileUrl'),
                    'downloads': p.get('_nDownloadCount', 0), 'likes': p.get('_nLikeCount', 0), 'views': p.get('_nViewCount', 0),
                    'ratings': sorted((p.get('_aContentRatings') or {}).values()) if isinstance(p.get('_aContentRatings'), dict) else [],
                    'nsfw': bool(p.get('_bHasContentRatings') or p.get('_aContentRatings')),
                    'license': re.sub('<[^>]+>', ' ', p.get('_sLicense') or '')[:300],
                    'category': (p.get('_aCategory') or {}).get('_sName', ''),
                    'files': [{'id': f['_idRow'], 'name': f['_sFile'], 'mb': round(f['_nFilesize'] / 1e6, 1), 'md5': f.get('_sMd5Checksum'),
                               'about': (f.get('_sDescription') or '')[:80], 'url': f.get('_sDownloadUrl'), 'ok': not f.get('_bContainsExe')}
                              for f in (p.get('_aFiles') or [])]})
        if n % 20 == 0: print('%d/%d' % (n, len(items)), flush=True)
        time.sleep(0.6)
    json.dump(res, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('%d mods -> %s' % (len(res), out))


def flatten(tmp, dst):
    """every archive's models/ and materials/ folders (wherever they sit) merged into <dst>/models and <dst>/materials; first file wins"""
    os.makedirs(dst)
    for d, subs, _ in os.walk(tmp):
        for s in list(subs):
            if s.lower() not in ('models', 'materials'): continue
            if any(x in ('models', 'materials') for x in os.path.relpath(d, tmp).lower().split(os.sep)): continue
            for d2, _, fs in os.walk(os.path.join(d, s)):
                for x in fs:
                    rel = os.path.relpath(os.path.join(d2, x), os.path.join(d, s)).lower()
                    q = os.path.join(dst, s.lower(), rel)
                    if os.path.exists(q): continue
                    os.makedirs(os.path.dirname(q), exist_ok=True); shutil.move(os.path.join(d2, x), q)
    shutil.rmtree(tmp, ignore_errors=True)


def cmd_get(lst, root, ids, max_mb):
    mods = {m['id']: m for m in json.load(open(lst, encoding='utf-8'))}
    for k, i in enumerate(ids, 1):
        m = mods[i]; dst = os.path.join(root, 'gb%d' % i)
        if os.path.isdir(dst): print('[%d/%d] gb%d have' % (k, len(ids), i), flush=True); continue
        tmp = dst + '.tmp'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        n = 0
        for f in m['files']:
            if f['mb'] > max_mb or not f['ok']: print('  skip %s (%.0f MB%s)' % (f['name'], f['mb'], '' if f['ok'] else ', contains programs')); continue
            arc = os.path.join(tmp, '_' + re.sub(r'[^A-Za-z0-9_.-]', '_', f['name'])[-60:])
            for k2 in range(4):                # downloads get cut short now and then: the md5 says so, so try again
                h = ''
                try:
                    with urllib.request.urlopen(urllib.request.Request(f['url'], headers=UA), timeout=180) as r, open(arc, 'wb') as w: shutil.copyfileobj(r, w)
                    h = hashlib.md5(open(arc, 'rb').read()).hexdigest()
                    if not f['md5'] or h == f['md5']: break
                    print('  %s: md5 differs (%d of %.1f MB), again' % (f['name'], os.path.getsize(arc), f['mb']), flush=True)
                except OSError as e: print('  %s: %s' % (f['name'], e), flush=True)
                time.sleep(10 * (k2 + 1))
            else:
                print('  %s: dropped' % f['name'], flush=True)
                if os.path.exists(arc): os.remove(arc)
                continue
            ex = os.path.join(tmp, 'f%d' % f['id']); os.makedirs(ex)
            r = subprocess.run([SEVENZIP, 'x', '-y', '-o' + ex, arc] + ['-ir!*' + e for e in KEEP] + ['-ir!*' + e + '.bz2' for e in KEEP], capture_output=True, text=True, errors='replace')
            os.remove(arc)
            for d, _, fs in os.walk(ex):              # FastDL copies (.mdl.bz2): unpacked, the packed one goes
                for x in fs:
                    q = os.path.join(d, x)
                    if x.lower().endswith('.bz2'):
                        try:
                            if not os.path.exists(q[:-4]):
                                with bz2.open(q) as b, open(q[:-4], 'wb') as w: shutil.copyfileobj(b, w)
                        except OSError: pass
                        os.remove(q)
            if r.returncode > 1: print('  %s: 7z exit %d' % (f['name'], r.returncode)); continue
            n += 1; time.sleep(1)
        for d, _, fs in os.walk(tmp):              # belt and braces: nothing but model data stays; no links
            for x in fs:
                q = os.path.join(d, x)
                if os.path.islink(q) or not x.lower().endswith(KEEP): os.remove(q)
        flatten(tmp, dst)
        print('[%d/%d] gb%d %s: %d archives' % (k, len(ids), i, m['title'][:50], n), flush=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    if a and a[0] == 'list': cmd_list(a[1], int(opt('--category', 7395)), int(opt('--pages', 30)))
    elif a and a[0] == 'get': cmd_get(a[1], a[2], [int(x) for x in opt('--ids', '').split(',') if x], float(opt('--max-mb', 250)))
    else: print(__doc__)
