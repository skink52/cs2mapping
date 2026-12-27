"""view_cpu.py: view_town.py's pictures on the processor (raster_cpu.py), while the graphics card belongs to another program.

  python test/gen/view_cpu.py map.vmap --out folder [--near=x,y,r] [--shot name=x,y,z,yaw,pitch[,fov]]... [--size 1600x900] [--no-props]
--near keeps only what stands within r of x, y (much faster). z is absolute here. AI-generated (Claude) for skink52."""
import argparse, glob, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)) + '/tools/gen')
import numpy as np
from PIL import Image
import view_town as V, town_mats, raster_cpu

OWN = [V.X.CS2 + '/content/csgo_addons/mg_coldfront/'] + sorted(glob.glob('F:/CS2Offload/coldfront_partb_20261228/*/addon/')); KEEP = {}


def picture(mat):
    """(picture, tint): our own materials from their sources (newest part first), stock ones through view_town.picture"""
    if mat in KEEP: return KEEP[mat]
    for o in OWN[::-1]:
        if not os.path.exists(o + mat): continue
        t = open(o + mat, encoding='utf8', errors='replace').read(); c = re.search(r'"?TextureColor1?"?\s+"([^"\[]+)"', t); k = re.search(r'"?g_vColorTint"?\s+"\[([^\]]+)\]"', t)
        f = next((q + c.group(1) for q in OWN[::-1] if c and os.path.exists(q + c.group(1))), None)
        if f: im = Image.open(f).convert('RGB'); im.thumbnail((1024, 1024)); KEEP[mat] = im, tuple(float(q) for q in k.group(1).split()[:3]) if k else (1, 1, 1); return KEEP[mat]
    KEEP[mat] = V.picture(mat), town_mats.TINT.get(mat, (1, 1, 1)); return KEEP[mat]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map'); ap.add_argument('--out', required=True); ap.add_argument('--near', default='')
    ap.add_argument('--shot', action='append', default=[]); ap.add_argument('--size', default='1600x900'); ap.add_argument('--no-props', action='store_true'); a = ap.parse_args(); V.X.polite(); t = time.time(); G, props = V.load(a.map); print('map read, %.0f s' % (time.time() - t), flush=True)
    n = [float(q) for q in a.near.split(',')] if a.near else None
    if not a.no_props:
        if n: props = [p for p in props if abs(p[1][0] - n[0]) < n[2] and abs(p[1][1] - n[1]) < n[2]]
        G.update(V.prop_mesh(props))
    out = {}
    for m, v in G.items():
        if 'chainlink' in m: continue
        if n: q = v.reshape(-1, 3, 8); c = q[:, :, :2].mean(1); v = q[(abs(c[:, 0] - n[0]) < n[2]) & (abs(c[:, 1] - n[1]) < n[2])].reshape(-1, 8)
        if not len(v): continue
        p = m.startswith('prop:'); im, tint = picture(m[5:] if p else m); im = Image.new('RGB', (4, 4), tuple(int(q) for q in np.array(im).reshape(-1, 3).mean(0))) if p else im
        out[m] = (v, im, dict(tint=tint, glow=.55 if '_lit' in m else 0.0, two=p))
    os.makedirs(a.out, exist_ok=True); W, H = map(int, a.size.split('x')); print('%d triangles, %.0f s' % (sum(len(v[0]) for v in out.values()) // 3, time.time() - t), flush=True)
    for s in a.shot:
        k, w = s.split('='); w = [float(q) for q in w.split(',')]; raster_cpu.draw(out, w[:3], w[3], w[4], w[5] if len(w) > 5 else 65.0, (W, H)).save('%s/%s.jpg' % (a.out, k), quality=88); print('%s, %.0f s' % (k, time.time() - t), flush=True)


if __name__ == '__main__': main()
