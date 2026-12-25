"""The wood's props (tools/p_woods.py) as deployable files: built, given far LODs, staged in out/step42/addon and out/addon, with the deploy list out/step42/deploy_files.txt and their sizes put into tools/prop_bounds.json.
usage: python tools/build_woods.py [prop names...]          a few minutes, 3 GB, on the processor; with names only those are rebuilt, the rest is staged as it was
Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import glob, json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
S = os.path.join(PROJ, 'out', 'step42'); B = os.path.join(S, 'build'); A = os.path.join(S, 'addon')
os.environ['TW_OUT'] = B
import p_woods as W          # noqa: E402

GEO = [n for n in W.NAMES if re.search('nest|breastwork|abatis|cable', n)]          # stock materials only: far LODs from lod_decimate


def smd_bounds(p):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for l in open(p):
        s = l.split()
        if len(s) >= 9 and s[0].isdigit():
            v = (-float(s[2]), float(s[1]), float(s[3])); lo = [min(a, b) for a, b in zip(lo, v)]; hi = [max(a, b) for a, b in zip(hi, v)]
    return [[round(x, 2) for x in lo], [round(x, 2) for x in hi]]


def log_ends():
    """25 Dec 2026, seen in CS2: the sawn ends of the logs shone white (Valve's wet boards at full brightness). They get the same boards in the brown of old wood; the trunk of step 28 too.
    Returns the staged names"""
    WET, END, STEP28 = 'materials/de_train/hr_train_s2/wood/hrts2_wood_floor_boards_02_wet.vmat', 'materials/tw/log_end.vmat', os.path.join(PROJ, 'out', 'step28', 'addon'); WARM = 'materials/models/tw/stock/boards_warm.vmat'
    t = open(os.path.join(STEP28, *WARM.split('/')), encoding='utf-8').read(); t, n = re.subn(r'g_vColorTint "[^"]+"', 'g_vColorTint "[0.360 0.280 0.190 0.000000]"', t); assert n == 1; new = {END: t.replace('boards_warm:', 'log_end:')}
    for m, root, old in [(m, A, WET) for m in ('wd_breastwork_a', 'wd_breastwork_b', 'wd_abatis_a', 'wd_abatis_b', 'wd_cable')] + [('log_fallen', STEP28, WARM.replace('warm', 'trench'))]:
        f = 'models/tw/%s/%s.vmdl' % (m, m); t = open(os.path.join(root, *f.split('/')), encoding='utf-8').read(); assert old in t or END in t, f; new[f] = t.replace(old, END)
    for f, t in new.items():
        for root in (A, os.path.join(PROJ, 'out', 'addon')): q = os.path.join(root, *f.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'w', encoding='utf-8', newline='\n').write(t)
    return set(new)


def main():
    names = [a for a in sys.argv[1:] if not a.startswith('-')] or W.NAMES; run = lambda *a: subprocess.run([sys.executable, '-u'] + list(a)).returncode
    if run(os.path.join(HERE, 'build_all_props.py'), *names, '--no-preview'): sys.exit('build_woods: a prop did not build: nothing staged')
    g = ['tw/' + n for n in GEO if n in names]
    if g and run(os.path.join(HERE, 'lod_decimate.py'), B, B, *g): sys.exit('build_woods: the far LODs failed: nothing staged')
    if os.path.isdir(A): shutil.rmtree(A)
    rel = set(); bj = os.path.join(HERE, 'prop_bounds.json'); bounds = json.load(open(bj)); rep = []
    for n in W.NAMES:
        d = 'models/tw/%s' % n; t = open(os.path.join(B, d, n + '.vmdl'), encoding='utf-8').read(); fs = set(re.findall(r'filename = "([^"]+\.smd)"', t)); rel |= fs | {'%s/%s.vmdl' % (d, n)}
        for v in set(re.findall(r'to = "([^"]+\.vmat)"', t)):
            if not os.path.isfile(os.path.join(B, v)): continue                          # Valve's own material
            rel.add(v); rel |= {q for q in re.findall(r'"(materials/[^"]+\.(?:png|tga))"', open(os.path.join(B, v), encoding='utf-8').read()) if os.path.isfile(os.path.join(B, q))}
        lod = sorted((f for f in fs if '_lod' in f), key=lambda f: int(re.search(r'_lod(\d)', f).group(1))); bounds['%s/%s.vmdl' % (d, n)] = smd_bounds(os.path.join(B, lod[0])); rep.append('%s %s' % (n, [(sum(1 for _ in open(os.path.join(B, f))) - 10) // 4 for f in lod]))
    stock = [r for r in rel if '/stock/' in r or '/tw/ground/' in r]; rel -= set(stock)      # the ground's mud has its own list (step 36); the stock copies are in the addon since the first props: not staged again
    for r in sorted(rel):
        for root in (A, os.path.join(PROJ, 'out', 'addon')): q = os.path.join(root, *r.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(os.path.join(B, *r.split('/')), q)
    rel |= log_ends()
    json.dump(bounds, open(bj, 'w'), indent=0)
    open(os.path.join(S, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('# 24 Dec 2026: the wood\'s new props; tools/build_woods.py. Compile every vmdl and vmat here\n' + ''.join('%s <- out/step42/addon/%s\n' % (r, r) for r in sorted(rel)))
    print('\n'.join(rep)); print('stock materials used, not staged: %s' % ' '.join(sorted(os.path.basename(x) for x in stock if x.endswith('.vmat')))); print('build_woods: %d files, %.1f MB -> out/step42/addon' % (len(rel), sum(os.path.getsize(os.path.join(A, *r.split('/'))) for r in rel) / 2 ** 20))


if __name__ == '__main__': main()
