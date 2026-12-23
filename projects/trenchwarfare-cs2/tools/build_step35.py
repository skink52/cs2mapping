"""Step 35: the rebuilt aircraft (tools/build_planes.py) as a deploy step. Copies exactly the files DEPLOY.txt names (sizes and hashes checked) to out/step35/addon,
writes out/step35/deploy_files.txt, and puts prop_hubs.json and planes.json into out/. Nothing is written outside out/; no compile.
usage: python tools/build_step35.py [--src D:/work/twbig/aircraft_out] [--out <root, default out/>] [--stage]          --stage: also into out/addon, where the checks look
deploy_tw.py leaves the old aircraft's own files out of the list when this step is in it. AI-generated (Claude) for skink52, 23 Dec 2026."""
import argparse, hashlib, os, shutil, sys
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    p = argparse.ArgumentParser(); p.add_argument('--src', default='D:/work/twbig/aircraft_out'); p.add_argument('--out', default=os.path.join(PROJ, 'out')); p.add_argument('--stage', action='store_true'); a = p.parse_args(); rows = [r.split('\t') for r in open(os.path.join(a.src, 'DEPLOY.txt')).read().split('\n') if r and r[0] != '#']
    for f, n, h in rows:          # everything is checked before anything is written
        q = os.path.join(a.src, 'addon', *f.split('/'))
        if not f.startswith(('models/tw/ext/plane_', 'materials/models/tw/ext/plane_')) or '..' in f or not os.path.isfile(q) or hashlib.sha256(open(q, 'rb').read()).hexdigest() != h: sys.exit('build_step35: %s is missing or changed: nothing written' % f)
    for root in [os.path.join(a.out, 'step35', 'addon')] + ([os.path.join(a.out, 'addon')] if a.stage else []):
        if 'step35' in root: shutil.rmtree(root, ignore_errors=True)
        for f, *_ in rows: d = os.path.join(root, *f.split('/')); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(os.path.join(a.src, 'addon', *f.split('/')), d)
    for j in ('prop_hubs.json', 'planes.json'): shutil.copyfile(os.path.join(a.src, j), os.path.join(a.out, j))
    open(os.path.join(a.out, 'step35', 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('# 23 Dec 2026: the rebuilt aircraft, their pilots and airscrews; tools/build_step35.py\n' + ''.join('%s <- out/step35/addon/%s\n' % (f, f) for f, *_ in rows)); print('build_step35: %d files%s' % (len(rows), ', also in out/addon' if a.stage else ''))


if __name__ == '__main__': main()
