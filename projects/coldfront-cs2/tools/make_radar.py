"""make_radar.py: radar picture, overview file, loading slides and map icon of mg_coldfront.

  python tools/make_radar.py [--out D:/work/warfare3/own/ui] [--layout data/layout_blockout.json] [--slides a.jpg b.jpg ...] [--fresh]
writes  <out>/addon/panorama/images/overheadmaps/mg_coldfront_radar_psd.png + .vtex        content side; 1024 pictures, 10 u a pixel, transparent off the play area
        <out>/game/resource/overviews/mg_coldfront.txt                                     GAME side (gotchas "Radar overview file": the copy in content is not read)
        <out>/addon/panorama/images/map_icons/screenshots/1080p/mg_coldfront[_N].png       with --slides, two or more (create/loading.py; then cf_hud.py --slides N, or nothing compiles them)
        <out>/addon/panorama/images/map_icons/map_icon_mg_coldfront.svg
        <out>/preview.png                                                                  the picture on CS2's dark ground with flags, bases and spawns drawn in, for the eye only
Ground, water and roads come from the layout's own height grid; what stands on it is every solid body the generator registers (C.solid of walls, cover, houses, landmarks),
so that a wall on the radar is a wall in the map. Flag letters are the HUD's. File form: monsoon's make_radar.py, which works in the game.
Checked offline only. AI-generated (Claude) for skink52."""
import argparse, hashlib, importlib, json, math, os, pickle, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(ROOT)); sys.path[:0] = [HERE + '/gen']
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

MAP, EXT, N, SS = 'mg_coldfront', 5120.0, 1024, 3; SCALE = 2 * EXT / N; PX = N * SS / (2 * EXT)
# heights of the ground -> grey; roads, water, bridges, closed houses, rooms, lines
LOW, HIGH = (72, 77, 77), (134, 137, 131); ROAD = (34, 32, 26); WATER, DEEP = (72, 104, 122), (52, 80, 100); BRIDGE = (178, 172, 156); HOUSE = (40, 43, 46); ROOM = (190, 181, 162); RUIN = (128, 121, 110)
LINE, WALL, LOWWALL, RAIL = (14, 16, 18), (20, 22, 24), (52, 54, 54), (60, 60, 58)


def px(x, y): return (x + EXT) * PX, (EXT - y) * PX


def world(layout, cache, fresh):
    """height grid, solids and road lines of the generator, cached by layout and generator files"""
    src = [layout] + sorted(os.path.join(HERE, 'gen', f) for f in os.listdir(HERE + '/gen') if f.endswith('.py')); h = hashlib.sha1(b''.join(open(f, 'rb').read() for f in src)).hexdigest()[:12]
    f = '%s/world_%s.pkl' % (cache, h)
    if os.path.exists(f) and not fresh: return pickle.load(open(f, 'rb'))
    import ctx as X
    C = X.Ctx(layout, cache + '/gen', 'full'); X.polite(); C.quick = True; M = {q: importlib.import_module(q) for q in ('ground', 'town', 'play', 'light')}
    for q in ('town', 'play', 'light', 'ground'): M[q].plan(C)
    for q in ('ground', 'town'): M[q].build(C)
    R = C.R; W = dict(x0=R.x0, y0=R.y0, cell=R.cell, sheet=np.array(R.sheet, np.float32), water=np.array(R.water, np.float32), bz=[float(z) for z in R.bz],
        solids=[([tuple(map(float, q)) for q in s[0]], float(s[1]), float(s[2]), str(s[3]), str(s[4])) for s in C.solids], roads=[dict(id=r['id'], line=r['line'], half=r['half'], kind=r['kind']) for r in M['ground'].road_lines(C)],
        houses=[[tuple(map(float, q)) for q in M['town'].H.house(C, i)[1]] for i in range(len(C.d['buildings']))])
    os.makedirs(cache, exist_ok=True); pickle.dump(W, open(f, 'wb')); return W


def draw(d, W):
    n = N * SS; ax = (np.arange(n) + .5) / PX - EXT; gx, gy = np.meshgrid(ax, -ax); ij = [((gy - W['y0']) / W['cell'] - .5).ravel(), ((gx - W['x0']) / W['cell'] - .5).ravel()]
    def grid(a, o=1): return ndi.map_coordinates(a, ij, order=o, mode='nearest').reshape(n, n).astype(np.float32)
    Z = grid(ndi.gaussian_filter(W['sheet'], 1.2)); play = Image.new('L', (n, n), 0); ImageDraw.Draw(play).polygon([px(*q) for q in d['boundary']], fill=255); play = np.asarray(play) > 0
    lo, hi = np.percentile(Z[play], [2, 98]); t = np.clip((Z - lo) / (hi - lo), 0, 1)[..., None]; im = (np.array(LOW) * (1 - t) + np.array(HIGH) * t).astype(np.float32)
    s = np.gradient(ndi.gaussian_filter(Z, 5)); shade = np.clip((s[0] * 1.0 - s[1] * .7) * PX * -40, -16, 16); im += shade[..., None]                                   # light from the north-west
    q = np.floor(Z / 64); im[q != ndi.minimum_filter(q, 3)] -= 9; del q, shade, s, t                                      # contour every 64 u
    a = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); g = ImageDraw.Draw(a)
    def poly(p, fill, line=None, w=1): q = [px(*c[:2]) for c in p]; g.polygon(q, fill=fill); (g.line(q + q[:2], fill=line, width=w, joint='curve') if line else None)
    def lane(ln, half, col): q = [px(*c[:2]) for c in ln]; g.line(q, fill=col, width=max(1, round(2 * half * PX)), joint='curve'); [g.ellipse([c[0] - half * PX, c[1] - half * PX, c[0] + half * PX, c[1] + half * PX], fill=col) for c in q[1:-1]]
    L = Image.new('L', (n, n), 0); g = ImageDraw.Draw(L)
    for r in W['roads']:
        if r['kind'] != 'ballast': lane(r['line'], r['half'], 255)
    for q in d['grounds']:
        if len(q['poly']) > 2 and q['id'] in ('market', 'mill_quay', 'crossing', 'base_w', 'base_e', 'gate_street_w', 'gate_street_e', 'farm_yard'): poly(q['poly'], 150)
    road = np.asarray(L, np.float32)[..., None] / 255; im = np.asarray(a, np.float32) + road * np.array(ROAD)
    rim = np.asarray(L) > 200; im[ndi.binary_dilation(rim, iterations=SS // 2 + 1) & ~rim] -= 20                                                                 # edge of the roads
    wz = np.where(W['water'] > -1e8, W['water'], np.nan); wet = grid((np.nan_to_num(wz, nan=-1e4) > W['sheet'] - 2).astype(np.float32)) > .5; dep = grid(np.clip(np.nan_to_num(wz, nan=-1e4) - W['sheet'], 0, 200))
    k = np.clip(dep / 90, 0, 1)[..., None]; im = np.where(wet[..., None], np.array(WATER) * (1 - k) + np.array(DEEP) * k, im); edge = ndi.binary_dilation(wet, iterations=SS // 2) & ~wet; im[edge] = LINE
    a = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); g = ImageDraw.Draw(a)
    for r in W['roads']:                                                                                                            # rails: two thin lines
        if r['kind'] == 'ballast': lane(r['line'], 34, RAIL); lane(r['line'], 22, tuple(HIGH))
    import shapes as S
    for b in d['bridges']:
        A, B = S.offsets([tuple(q[:2]) for q in b['line']], b['w'] / 2); poly(A + B[::-1], BRIDGE); [g.line([px(*q) for q in e], fill=LINE, width=SS, joint='curve') for e in (A, B)]
    for c in d['canopies']:
        if 'poly' in c or 'at' in c: poly(poly_of(c), tuple(int(v * .82) for v in ROOM))
    enter = [bool(b.get('doors')) for b in d['buildings']]; T = 13.0
    for b, p, e in zip(d['buildings'], W['houses'], enter): poly(p, RUIN if b.get('state') == 'ruin' else ROOM if e else HOUSE, LINE, round(SS * 1.6))
    for (p, z0, z1, tag, kind) in sorted(W['solids'], key=lambda s: s[2]):                                                                              # everything else that stops a man
        c = S.centre(p)
        if tag == 'edge' or not S.inside(*c, d['boundary']) or tag in ('floor', 'stair', 'cellar') or re.search(' (deck|rail)$', tag) or z1 < surf(W, *c) + 40 or (z0 > surf(W, *c) + 60 and 'parapet' not in tag): continue
        i = next((i for i, q in enumerate(W['houses']) if S.inside(*c, q)), None); hz = z1 - surf(W, *c)
        if i is not None and (z0 > W['bz'][i] + 40 or (tag != d['buildings'][i]['id'] and hz < 60)): continue                          # what lies upstairs, tables
        if i is not None and not enter[i] and d['buildings'][i].get('state') != 'ruin': continue
        poly(p, WALL if hz >= 72 else LOWWALL, WALL if hz >= 72 else LOWWALL, SS // 2)
    for b, p, e in zip(d['buildings'], W['houses'], enter):
        for o in b.get('doors') or []:                                                                                                  # openings show as gaps
            x, y = o[:2]; k = min(range(len(p)), key=lambda k: S.arc([p[k - 1], p[k]], (x, y))[1]); u = np.subtract(p[k], p[k - 1]); u = u / np.hypot(*u); w = max(o[2], 40) / 2 if len(o) > 2 else 32
            g.line([px(x - u[0] * w, y - u[1] * w), px(x + u[0] * w, y + u[1] * w)], fill=(214, 206, 188), width=round(SS * 2.2))
    a = np.asarray(a, np.float32); rim = play ^ ndi.binary_erosion(play, iterations=SS); al = np.where(play, 255, 0).astype(np.float32); soft = ndi.distance_transform_edt(~play) / PX
    al = np.maximum(al, 96 * np.clip(1 - soft / 420, 0, 1) ** 1.5); a[~play] *= .55; a[rim] = (206, 200, 184); out = np.dstack([np.clip(a, 0, 255), al]).astype(np.uint8)
    pre = out.astype(np.float32); pre[..., :3] *= pre[..., 3:] / 255; q = pre.reshape(N, SS, N, SS, 4).mean((1, 3)); q[..., :3] /= np.maximum(q[..., 3:], 1) / 255; return Image.fromarray(np.clip(q + .5, 0, 255).astype(np.uint8), 'RGBA')


def poly_of(o):
    if 'poly' in o: return [tuple(q) for q in o['poly']]
    import shapes as S
    return S.rect(tuple(o['at']), tuple(o.get('size') or (2 * o.get('r', 60),) * 2), o.get('yaw', 0.0))


def surf(W, x, y): return float(W['sheet'][min(max(int((y - W['y0']) / W['cell']), 0), W['sheet'].shape[0] - 1), min(max(int((x - W['x0']) / W['cell']), 0), W['sheet'].shape[1] - 1)])


def overview(d):
    s = {k: np.mean(d['bases'][k]['spawns'], 0) for k in d['bases']}; f = lambda q: ((q[0] + EXT) / (2 * EXT), (EXT - q[1]) / (2 * EXT)); w, e = f(s['west']), f(s['east'])
    return ('// mg_coldfront radar, made by tools/make_radar.py (AI-generated). Goes into the GAME folder of the addon.\n"%s"\n{\n\t"material"\t"overviews/%s_radar"\n\t"pos_x"\t\t"%d"\n\t"pos_y"\t\t"%d"\n\t"scale"\t\t"%.4f"\n'
        '\t"rotate"\t"0"\n\t"zoom"\t\t"1.0"\n\n\t"CTSpawn_x"\t"%.3f"\n\t"CTSpawn_y"\t"%.3f"\n\t"TSpawn_x"\t"%.3f"\n\t"TSpawn_y"\t"%.3f"\n}\n') % (MAP, MAP, -EXT, EXT, SCALE, *w, *e)


def vtex():
    sys.path.append(REPO + '/tools'); import radarvtex; return radarvtex.text('panorama/images/overheadmaps/%s_radar_psd.png' % MAP, N)      # lossless (repo rule)


ICON = ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><path fill="#ffffff" fill-rule="evenodd" d="M32 2 60 12v20c0 15-12 25-28 30C16 57 4 47 4 32V12zM32 7 9 15v17c0 12 9 20 23 25 14-5 23-13 23-25V15z"/>'
    '<path fill="#ffffff" d="M14 22h11v5h4v-5h6v5h4v-5h11v8H14zM14 33h8v13l-8-7zM25 33h6l-3 4 4 4-4 5 3 6-6-3zM39 33h11v6l-11 9-3-5 4-4-4-4z"/></svg>\n')                     # shield with a broken wall


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--out', default=os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/ui')
    p.add_argument('--layout', default=ROOT + '/data/layout_blockout.json'); p.add_argument('--slides', nargs='*', default=[]); p.add_argument('--fresh', action='store_true'); a = p.parse_args()
    d = json.load(open(a.layout, encoding='utf8')); W = world(a.layout, a.out + '/work', a.fresh); im = draw(d, W); w = lambda f: (os.makedirs(os.path.dirname(a.out + '/' + f), exist_ok=True), a.out + '/' + f)[1]
    im.save(w('addon/panorama/images/overheadmaps/%s_radar_psd.png' % MAP)); open(w('addon/panorama/images/overheadmaps/%s_radar_psd.vtex' % MAP), 'w', newline='\n').write(vtex())
    open(w('game/resource/overviews/%s.txt' % MAP), 'w', newline='\n').write(overview(d)); open(w('addon/panorama/images/map_icons/map_icon_%s.svg' % MAP), 'w', newline='\n').write(ICON)
    v = Image.new('RGBA', im.size, (18, 20, 22, 255)); v.alpha_composite(im); g = ImageDraw.Draw(v); f = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 20) if os.path.exists('C:/Windows/Fonts/arialbd.ttf') else ImageFont.load_default()
    P = lambda q: ((q[0] + EXT) / SCALE, (EXT - q[1]) / SCALE)
    for q in d['flags']: x, y = P(q['at']); r = q['r'] / SCALE; g.ellipse([x - r, y - r, x + r, y + r], outline=(255, 214, 90, 255), width=2); g.text((x, y), q['id'], fill=(255, 214, 90, 255), font=f, anchor='mm')
    for k, c in (('west', (104, 163, 229, 255)), ('east', (234, 190, 84, 255))): [g.ellipse([x - 2, y - 2, x + 2, y + 2], fill=c) for x, y in map(P, d['bases'][k]['spawns'])]
    v.convert('RGB').save(w('preview.png'))
    if a.slides:
        sys.path.append(REPO + '/create'); import loading; print('slides:', loading.write_slides(a.out + '/addon', MAP, a.slides), '-> tools/cf_hud.py --slides %d' % len(a.slides))
    print(overview(d)); print('written to', a.out)


if __name__ == '__main__': main()
