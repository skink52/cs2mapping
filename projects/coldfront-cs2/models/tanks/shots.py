"""Pictures of the built tanks (reads <out>/<side>.pkl from build.py), drawn with our own renderer on the GPU; nothing here says how CS2 shows them.

    python shots.py                 all sheets of both tanks -> renders/*.png (each under 1.5 MB)
    python shots.py w --sheet eye   one sheet: silhouette, ortho, eye, close, lods, far, skins, belt, wreck, move
    python shots.py w --clay        plain grey instead of textures (also automatic when build.py ran with --mesh)

Eye views: 64 u above the ground, 80 to 150 u from the hull's side, 75 degrees wide, as a player sees the tank. AI-generated (Claude) for skink52.
"""
import argparse, os, pickle, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import tankkit as K
import tankgl as G
import tankpaint as TP
from tankkit import R
from build import OUT, LOD_AT

DIR = os.path.join(K.HERE, 'renders'); FOV = 75.0


class Tank:
    def __init__(s, side, out=OUT): q = pickle.load(open(os.path.join(out, side + '.pkl'), 'rb')); s.maps = q.pop('tex'); s.marks = None; s.__dict__.update(q); s.bx = {}

    def tex(s, a, skin):
        if not s.maps: return None
        t = s.maps[a]; k = next((q for q in (skin, skin.replace('camo', 'green')) if q in t), next(iter(t))); q = s.bx.get((a, k)); s.bx[(a, k)] = q = q or G.pack_tex(t[k]); return q

    def belt_tex(s, i): q = s.bx.get(('belt', i)); s.bx[('belt', i)] = q = q or G.pack_tex(s.belt[i]); return q

    def items(s, lod=0, skin='camo', yaw=0.0, elev=0.0, mg=(0.0, 0.0), phase=0, at=(0, 0, 0), rot=None, clay=False, only=None, tint=None, dmg=None):
        """draw list of the assembled tank: turret yaw, gun elevation up, roof gun (yaw, pitch up), track phase 0..8, placed at `at`; dmg: the damaged body group where the tank has one (default: with the *_dmg skins)"""
        dmg = 'dmg' in skin if dmg is None else dmg; pn = lambda n: n + '_dmg' if dmg and n + '_dmg' in s.P else n
        r0, at = (np.eye(3) if rot is None else rot), np.asarray(at, float); T = R('z', yaw); rg, tr, pm = np.array(K.RING), np.array(K.TRUNNION), s.piv['roof_mg']
        pose = dict(hull=(np.eye(3), np.zeros(3)), turret=(T, rg), barrel=(T @ R('y', -elev), rg + T @ tr), roof_mg=(T @ R('z', mg[0]) @ R('y', -mg[1]),
            rg + T @ (pm - rg)))
        out = []; tn = {'tint': tint} if tint else {}
        def add(n, m, uv, tex, q=(np.eye(3), np.zeros(3))): out.append(dict(name=n, V=m.V, N=m.N, UV=uv, F=m.F, tex=tex, R=r0 @ q[0], t=r0 @ q[1] + at, **tn))
        for n in ('hull', 'turret', 'barrel', 'roof_mg'):
            if not only or n in only: add(n, s.P[pn(n)][lod], s.UV[pn(n)][lod], None if clay else s.tex('a' if n == 'hull' else 'b', skin), pose[n])
        mk = getattr(s, 'marks', None)
        for n in ('hull', 'turret', 'barrel', 'roof_mg') if mk and mk['tex'] and lod < 2 and not clay else ():          # painted marks (decalkit.py): LOD0 and 1 only
            if (not only or n in only) and pn(n) in mk['mesh']:
                d_ = '_dmg' * ('dmg' in skin); k = next((q for q in (skin, 'camo' + d_, 'green' + d_) if q in mk['tex']), next(iter(mk['tex']))); x = mk['tex'][k]; m = mk['mesh'][pn(n)][lod]; s.bx[('marks', k)] = q = s.bx.get(('marks', k)) or G.pack_tex(dict(x, metal=x['rough'] * 0, normal=np.full(x['color'].shape, (128, 128, 255), np.uint8)))
                if len(m.F): add(n + '_marks', m, m.UV, q, pose[n]); out[-1]['blend'] = True
        for n, f in (('track_l', lambda m: m), ('track_r', K.mirrored)):
            if not only or n in only:
                w_ = skin.replace('_dmg', ''); w_ = w_ if w_ == 'winter' or TP.of(getattr(s, 'side', ''), w_).get('wheels') else 'camo'; sp = getattr(s, 'spin', None) or {}; sp = sp.get(w_) if phase == 8 else None
                if sp and not clay: s.bx[('spin', w_)] = s.bx.get(('spin', w_)) or G.pack_tex(sp)          # the blur skin of the tracks
                add(n, f(s.P['gear'][lod]), s.UV['gear'][lod], None if clay else s.bx[('spin', w_)] if sp else s.tex('a', w_)); b = f(s.P['belt'][lod]); add(n + '_belt', b, b.UV, s.belt_tex(phase))
        return out

    def wreck(s, lod=0, at=(0, 0, 0), clay=False):
        m = s.P['wreck'][lod]; o = [dict(name='wreck', V=m.V, N=m.N, UV=s.UV['wreck'][lod], F=m.F, tex=None if clay else s.tex('w', 'burnt'), R=np.eye(3), t=np.asarray(at, float))]
        if getattr(s.P['wreck_belt'][lod], 'pair', False):          # both tracks in one mesh with a burnt belt of its own
            b = s.P['wreck_belt'][lod]; s.bx['wb'] = q = s.bx.get('wb') or G.pack_tex(s.wbelt); o.append(dict(name='belt', V=b.V, N=b.N, UV=b.UV, F=b.F, tex=None if clay else q, R=np.eye(3), t=np.asarray(at, float))); return o
        for f in (lambda q: q, K.mirrored): b = f(s.P['wreck_belt'][lod]); o.append(dict(name='belt', V=b.V, N=b.N, UV=b.UV, F=b.F, tex=s.belt_tex(0), R=np.eye(3), t=np.asarray(at, float)))
        return o


def font(n):
    try: return ImageFont.truetype('arial.ttf', n)
    except OSError: return ImageFont.load_default()


def label(a, text):
    im = Image.fromarray(a); d = ImageDraw.Draw(im); f = font(15); w = d.textlength(text, font=f); d.rectangle((0, 0, w + 12, 22), fill=(20, 20, 20))
    d.text((6, 3), text, fill=(235, 235, 225), font=f); return np.asarray(im)


def sheet(rows, name, title):
    """rows of equal-height pictures -> one PNG under 1.5 MB, title bar on top"""
    W = max(sum(a.shape[1] for a in r) for r in rows); rows = [np.hstack(r + [np.full((r[0].shape[0], W - sum(a.shape[1] for a in r), 3), 30, np.uint8)]) for r in rows]
    bar = np.full((28, W, 3), 20, np.uint8); im = Image.fromarray(bar)
    ImageDraw.Draw(im).text((8, 5), title + '  -  rendered with our own renderer', fill=(235, 235, 225), font=font(16))
    im = Image.fromarray(np.vstack([np.asarray(im)] + rows)); os.makedirs(DIR, exist_ok=True); p = os.path.join(DIR, name + '.png'); im.save(p, optimize=True)
    while os.path.getsize(p) >= 1.45e6 and im.width > 1100: im = im.resize((int(im.width * 0.92), int(im.height * 0.92)), Image.LANCZOS); im.save(p, optimize=True)
    print('  %s %d x %d, %.2f MB' % (p, im.width, im.height, os.path.getsize(p) / 1e6), flush=True)


def ortho(items, d, half, W, H, at=(0, 0, 52), mode='lit', ground=False, **kw):
    return G.render(items, None, None, W, H, view=dict(M=G.ortho_view(d, at, half, W / H), d=np.asarray(d, float)), mode=mode, ground=ground, **kw)


SIDES = dict(left=(0, 1, 0), right=(0, -1, 0), front=(1, 0, 0), rear=(-1, 0, 0), top=(0, 0, 1))          # from the tank towards the viewer


def silhouette(tanks):
    """black outlines of both, same scale, with the shared box and pivots drawn in"""
    rows = []
    for v, (W, H, half, at) in dict(left=(1000, 310, 71, (66, 0, 66)), front=(560, 310, 71, (0, 0, 66)), top=(1000, 370, 85, (66, 0, 50))).items():
        r = []
        for t in tanks:
            a = ortho(t.items(0, clay=True, tint=(0.03, 0.035, 0.03)), SIDES[v], half, W, H, at, 'flat'); im = Image.fromarray(a); d = ImageDraw.Draw(im)
            M = G.ortho_view(SIDES[v], at, half, W / H); q = lambda p: tuple(((M @ np.append(np.asarray(p, float), 1))[:2] * [1, -1] * 0.5 + 0.5) * [W, H])
            L, B, Hh = K.BOX; cs = [q((x, y, z)) for x in (-L / 2, L / 2) for y in (-B / 2, B / 2) for z in (0, Hh)]; xs, ys = zip(*cs)
            d.rectangle((min(xs), min(ys), max(xs), max(ys)), outline=(210, 60, 40), width=2)
            for p, c in ((K.RING, (40, 120, 230)), (np.array(K.RING) + K.TRUNNION, (240, 160, 20)), (np.array(K.RING) + K.TRUNNION + [K.MUZZLE, 0, 0], (240, 160, 20)),
                (t.piv['roof_mg'], (60, 190, 80))):
                x, y = q(p); d.ellipse((x - 5, y - 5, x + 5, y + 5), outline=c, width=3)
            r.append(label(np.asarray(im), '%s  %s' % (t.name, v)))
        rows.append(r)
    H = 310; a = ortho(tanks[0].items(0, clay=True, tint=(0.02, 0.10, 0.50)), SIDES['left'], 71, 1000, H, (66, 0, 66), 'flat')
    if len(tanks) == 2:
        b = ortho(tanks[1].items(0, clay=True, tint=(0.60, 0.05, 0.02)), SIDES['left'], 71, 1000, H, (66, 0, 66), 'flat')
        rows[1].append(label(((a.astype(int) + b) // 2).astype(np.uint8), 'over each other: W blue, E red'))
    sheet(rows, 'silhouettes', 'Silhouettes, one scale. Red box 300 x 146 x 105; blue ring centre, orange trunnion and muzzle, green roof gun pivot')


def ortho_sheet(t, clay):
    i = t.items(clay=clay, mg=(0, 0));
    rows = [[label(ortho(i, SIDES['left'], 86, 1000, 380, (66, 0, 66)), 'left'), label(ortho(i, SIDES['front'], 70, 440, 380), 'front'), label(ortho(i, SIDES['rear'], 70, 440, 380), 'rear')],
            [label(ortho(i, SIDES['top'], 99, 1000, 440, (66, 0, 50)), 'top'), label(ortho(i, (0.6, 0.62, 0.45), 150, 440, 440, (40, 0, 60)), 'front left'),
            label(ortho(i, (-0.62, -0.6, 0.5), 150, 440, 440, (20, 0, 60)), 'rear right')], [label(ortho(i, SIDES['right'], 86, 1000, 380, (66, 0, 66)), 'right')]]
    sheet(rows, t.name + '_ortho', t.name + ': front, side, rear, top')


def eye(t, clay):
    i = t.items(clay=clay, yaw=-12, elev=3); v = []
    for tx, e, a in (('80 u, front left', (190, 150, 64), (40, 10, 62)), ('100 u, left', (20, 173, 64), (10, 0, 60)), ('150 u, front', (300, 55, 64), (0, 0, 66)),
        ('120 u, rear right', (-225, -140, 64), (-20, 0, 58)), ('100 u, left rear', (-170, 160, 64), (-20, 0, 58)), ('crouched, 80 u', (110, 150, 40), (20, 0, 58))):
        v.append(label(G.render(i, e, a, 800, 450, FOV, ground=True), tx))
    sheet([v[k:k + 2] for k in (0, 2, 4)], t.name + '_eye', t.name + ': eye height 64 u, 75 degrees wide')


def close(t, clay):
    i = t.items(clay=clay); v = []
    for tx, e, a in (('hub and track', (62, 118, 30), (62, 66, 18)), ('turret front', (150, 95, 105), (45, 5, 84)), ('running gear', (60, 135, 50), (45, 60, 30)),
        ('engine deck', (-190, 70, 125), (-80, 0, 58)), ('from the roof gunner', (*t.info['points']['mg_seat'][:2], 126), (75, t.info['points']['mg_seat'][1] * 0.6, 98)),
        ('into the hatch', (-75, t.piv['roof_mg'][1] * 2.2, 160), (-8, t.piv['roof_mg'][1], 104)), ('turret side', (-10, 125, 90), (-10, 30, 82)), ('muzzle', (330, 40, 90),
        (270, 0, 82))):
        v.append(label(G.render(i, e, a, 800, 450, 60, ground=True), tx))
    sheet([v[k:k + 2] for k in range(0, len(v), 2)], t.name + '_close', t.name + ': close, 60 to 100 u')


def lods(t, clay):
    rows = []
    for l, d in enumerate(LOD_AT):
        # a 600 px cut out of a 1920 px screen
        i = t.items(l, clay=clay); u = np.array([0.55, 0.80]); u /= np.linalg.norm(u); e = u * (d + 110)
        f = 2 * np.degrees(np.arctan(np.tan(np.radians(FOV) / 2) * 600 / 1920))
        big = G.render(i, (185, 190, 90), (30, 0, 52), 700, 400, 62, ground=True); a = G.render(i, (*e, 64), (20, 0, 50), 600, 400, f if l else FOV * 0.6, ground=True)
        rows.append([label(big, 'LOD%d, %d triangles' % (l, sum(len(x['F']) for x in i))), label(G.render(i, (185, 190, 90), (30, 0, 52), 700, 400, 62, mode='clay',
            wire=True, ground=True), 'wire'), label(a, 'at %d u, 1:1 of 1080p' % d if l else 'at %d u' % d)])
    sheet(rows, t.name + '_lods', t.name + ': levels of detail')


def far(t, clay):
    """each LOD switch as a pair, 1:1 of a 1080p screen (small ones doubled or more), and what a gunner 3,200 u above sees through a narrow view"""
    rows = []; wr = 'wreck' in t.P
    for l in (1, 2, 3):
        d = LOD_AT[l]; r = []; w = (448, 224, 112)[l - 1]; fov = 2 * np.degrees(np.arctan(np.tan(np.radians(FOV) / 2) * w / 1920)); fov = 2 * np.degrees(np.arctan(np.tan(np.radians(fov / 2)) * 9 / 16))
        for a in (40, 215):
            q = np.radians(a); e = (np.cos(q) * d, np.sin(q) * d, 64 + 0.12 * d)
            for k in (l - 1, l): r.append(label(np.asarray(Image.fromarray(G.render(t.items(k, clay=clay), e, (10, 0, 52), w, w * 9 // 16, fov, ground=True)).resize((448, 252), Image.NEAREST)), 'LOD%d at %d u%s' % (k, d, ', x%d' % (448 // w) if w < 448 else '')))
        rows.append(r)
    up = [('camo', t.items(1, clay=clay, yaw=25)), ('winter', t.items(1, clay=clay, yaw=25, skin='winter') if 'winter' in t.maps.get('a', {}) else None), ('damaged', t.items(1, clay=clay, yaw=25, skin='camo_dmg') if 'camo_dmg' in t.maps.get('a', {}) else None), ('wreck', t.wreck(1, clay=clay) if wr else None)]
    rows.append([label(G.render(i, (900, 500, 3200), (10, 0, 50), 448, 336, 7.5, ground=True), 'from 3,200 u above: ' + n) for n, i in up if i]); sheet(rows, t.name + '_far', t.name + ': before and after each LOD switch, and from the gunship')


def skins(t, clay):
    rows = []
    for s in [k for k in t.maps.get('a', {'camo': 0})]:
        i = t.items(skin=s, clay=clay, yaw=15)
        rows.append([label(G.render(i, (200, 165, 64), (25, 5, 58), 700, 394, 70, ground=True), s), label(G.render(i, (-190, -150, 90), (-20, 0, 58), 700, 394, 70,
            ground=True), s)])
    sheet(rows, t.name + '_skins', t.name + ': skins')


def belt(t, clay):
    v = []
    for p in range(9):
        v.append(label(G.render(t.items(phase=p, clay=clay, only=('track_l', 'hull')), (165, 125, 45), (110, 58, 28), 440, 300, 50, ground=True), 'phase %d' % p if p < 8
            else 'blur (skin 8)'))
    sheet([v[k:k + 3] for k in (0, 3, 6)], t.name + '_belt', '%s: track phases, %.3f u each' % (t.name, t.info['belt']['phase_step']))


def wreck(t, clay):
    if 'wreck' not in t.P: return
    i = t.wreck(clay=clay)
    v = [label(G.render(i, e, a, 800, 450, FOV, ground=True), tx) for tx, e, a in (('front left', (190, 160, 64), (30, 0, 55)), ('left', (0, 190, 64), (0, 0, 55)),
        ('rear right', (-210, -150, 64), (-20, 0, 55)))] + [label(G.render(t.wreck(2, clay=clay), (190, 160, 64), (30, 0, 55), 800, 450, FOV, ground=True), 'LOD2')]
    v += [label(G.render(i, e, a, 800, 450, FOV * 0.8, ground=True), tx) for tx, e, a in (('from a window, left', (70, 190, 170), (0, 0, 45)), ('from a window, right rear', (-190, -140, 170), (-10, 0, 45)))]
    sheet([v[:2], v[2:4], v[4:]], t.name + '_wreck', t.name + ': wreck')


def move(t, clay):
    v = [label(G.render(t.items(clay=clay, yaw=y, elev=e, mg=m), c, (0, 0, 70), 620, 360, 75, ground=True), 'turret %d, gun %+d, roof gun %d / %+d' % (y, e, *m)) for y, e,
        m, c in ((0, 18, (0, 0), (210, 190, 80)), (0, -8, (0, 60), (210, 190, 80)), (90, 0, (45, 20), (190, 250, 90)), (180, -8, (0, -12), (-150, 250, 100)),
        (150, -8, (-90, 0), (-210, 190, 110)), (-60, 10, (180, 0), (230, -190, 90)))]
    sheet([v[k:k + 3] for k in (0, 3)], t.name + '_move', t.name + ': full movement')


SHEETS = dict(ortho=ortho_sheet, eye=eye, close=close, lods=lods, far=far, skins=skins, belt=belt, wreck=wreck, move=move)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('side', nargs='?', choices=('w', 'e'))
    ap.add_argument('--sheet', default='all'); ap.add_argument('--clay', action='store_true'); ap.add_argument('--out', default=OUT); a = ap.parse_args()
    want = list(SHEETS) + ['silhouette'] if a.sheet == 'all' else a.sheet.split(',')
    if 'silhouette' in want: silhouette([Tank(s, a.out) for s in 'we' if os.path.exists(os.path.join(a.out, s + '.pkl'))]); G.free()
    for s in a.side or 'we':
        t = Tank(s, a.out)
        for n in want:
            if n in SHEETS and (n != 'skins' or t.maps): SHEETS[n](t, a.clay or not t.maps)
        G.free()
