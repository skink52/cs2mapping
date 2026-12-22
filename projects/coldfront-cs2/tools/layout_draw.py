"""Pictures of a mg_coldfront layout JSON (layout_schema.md): a labelled top view and shaded grey-box 3D views (moderngl, on the GPU).

  python tools/layout_draw.py x.json [--out DIR] [--top] [--heat sight,longest,vis,cover,west,east,front,tank] [--cam oblique --cam gunship:210:40 --cam eye:-800,120:90]
                              [--size 1920x1080] [--px 2400] [--no-eval]
  default without --top, --heat or --cam: the plain top view, one oblique view, one gunship view

  --cam  oblique | north | east | west | south | plan            the whole map from that side
         gunship[:degrees on the orbit[:FOV[:x,y aimed at]]]     FOV as CS2 counts it: 90 wide, 40 and 20 zoomed (default 0, 90, orbit centre)
         eye:x,y[:yaw[:FOV]]  or  "eye at x,y"                   standing eye, 64 u over the ground or deck; yaw 0 = east, 90 = north
         cam:x,y,z:tx,ty,tz[:FOV]                                any camera
  --heat colours the sample places of the evaluation: sight = share of views over 2,000 u, longest = longest view from there, vis = share of
         buildings and props possibly visible, cover = distance to cover, west / east = seconds from that base, front = who is there first, tank = ground a hull reaches
Top views run layout_eval first when x.eval.npz / .json is missing or older than the layout (walking paths, times, score); --no-eval draws without.
Files: x.top.png, x.top_<heat>.png, x.<cam>.png. Grey-box pictures of the JSON, not of the map. Written by Claude (AI); not hand-written.
"""
import argparse, json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_core as C

COL = dict(field=(142, 150, 112), asphalt=(92, 94, 98), slab=(150, 148, 142), cobble=(136, 126, 116), dirt=(140, 118, 88), gravel=(150, 142, 128), rail=(112, 100, 90), path=(168, 152, 116), water=(74, 112, 138), woods=(86, 108, 74),
           west=(38, 92, 178), east=(188, 52, 38), tank=(226, 120, 10), foot=(20, 130, 70), closed=(128, 122, 118), enter=(206, 142, 92))


def font(px, bold=False):
    for n in (('segoeuib.ttf', 'arialbd.ttf') if bold else ('segoeui.ttf', 'arial.ttf')):
        try: return ImageFont.truetype(n, int(px))
        except OSError: pass
    return ImageFont.load_default(int(px))


class Pen:
    """draws map coordinates (u, +y up) on a supersampled image"""

    def __init__(self, R, px, ss=2):
        self.R = R; self.s = px * ss / (R.nx * R.cell); self.ss = ss; self.W, self.H = px * ss, int(round(R.ny * R.cell * self.s)); self.im = Image.new('RGB', (self.W, self.H), COL['field']); self.d = ImageDraw.Draw(self.im, 'RGBA')

    def p(self, q): return ((q[0] - self.R.x0) * self.s, self.H - (q[1] - self.R.y0) * self.s)

    def poly(self, P, fill=None, line=None, w=1): Q = [self.p(q) for q in P]; self.d.polygon(Q, fill=fill); line and self.d.line(Q + [Q[0]], fill=line, width=int(w * self.ss), joint='curve')

    def line(self, P, fill, w, units=False, dash=None):
        w = max(1, int(round(w * self.s if units else w * self.ss)))
        if dash:
            q, s = C.resample(P, dash / 2)
            for i in range(0, len(q) - 1, 2): self.d.line([self.p(q[i]), self.p(q[i + 1])], fill=fill, width=w)
            return
        Q = [self.p(q) for q in P]; self.d.line(Q, fill=fill, width=w, joint='curve')
        if w > 6:
            for x, y in Q[1:-1] if len(Q) > 2 else []: self.d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=fill) if len(fill) < 4 or fill[3] == 255 else None

    def circle(self, c, r, fill=None, line=None, w=1, px=False, dash=None):
        if dash: a = np.linspace(0, 2 * math.pi, 129); return self.line(np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1), line, w, dash=dash)
        x, y = self.p(c); r = r * (self.ss if px else self.s); self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=line, width=int(w * self.ss))

    def text(self, c, t, px, fill=(20, 20, 24), bold=False, anchor='mm', halo=(255, 255, 255), dx=0, dy=0): x, y = self.p(c); self.d.text((x + dx * self.ss, y + dy * self.ss), t, font=font(px * self.ss, bold), fill=fill, anchor=anchor, stroke_width=int(2 * self.ss) if halo else 0, stroke_fill=halo)


def ground(R, px, ss=1, marks=False):
    """ground colours only: fields, woods, roads, water (also the terrain texture of the 3D view)"""
    L = R.L; g = Pen(R, px, ss); n = np.random.default_rng(3)
    a = np.asarray(g.im, np.float32); small = Image.fromarray((n.uniform(0, 255, (R.ny // 24 + 2, R.nx // 24 + 2))).astype('u1')).resize((g.W, g.H), 3); a += (np.asarray(small, np.float32)[..., None] - 128) * .07; g.im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); g.d = ImageDraw.Draw(g.im, 'RGBA')
    for w in L['woods']: g.poly(C.poly_of(w), COL['woods'])
    for h in L['hedges']: g.line(h['line'], (104, 118, 80), h['t'] + 50, True)
    GC = dict(farm_yard=(122, 110, 92), mill_quay=(126, 118, 110), market=(138, 130, 122), rail_yard=(92, 86, 82), crossing=(150, 148, 142), gate_street_w=(130, 122, 112), gate_street_e=(130, 126, 120), base_w=(134, 128, 118), base_e=(140, 134, 126))
    for o in L.d.get('grounds', []):
        if len(o.get('poly') or []) > 2: g.poly(np.array(o['poly'], float), GC.get(o['id'], (134, 126, 114)))
    for r in sorted(L['roads'], key=lambda r: r.get('surface') != 'path'):
        c = COL.get(r.get('surface', 'asphalt'), COL['asphalt']); w = r.get('w', 300); g.line(r['line'], tuple(int(v * .82) for v in c), w + 24, True); g.line(r['line'], c, w, True)
        if r.get('surface') == 'rail': [g.line(np.array(r['line'], float)[:, :2] + (0, o), (70, 62, 58), 8, True) for o in (-30, 30)]
    wet = R.water > R.ground
    if wet.any():
        m = np.asarray(Image.fromarray((wet[::-1] * 255).astype('u1')).resize((g.W, g.H), 2), np.float32)[..., None] / 255; dep = np.asarray(Image.fromarray(np.clip((R.water - R.ground)[::-1], 0, 255).astype('u1')).resize((g.W, g.H), 2), np.float32)[..., None]
        a = np.asarray(g.im, np.float32); a = a * (1 - m * .85) + np.array(COL['water']) * np.clip(1.15 - dep / 260, .6, 1.2) * m * .85; g.im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); g.d = ImageDraw.Draw(g.im, 'RGBA')
    if marks:
        for f in L.flags: g.circle(f['at'], f.get('r', 350), line=(240, 236, 220), w=max(1, 6 * g.s)) if 'poly' not in f else g.poly(f['poly'], None, (240, 236, 220), max(1, 6 * g.s))
        for b in L['tank_parks']: g.poly(C.rot_box(b['at'], (360, 200), b.get('yaw', 0)), (110, 108, 104))
    return g


def ramp(v):
    """0..1 -> blue-white-red-like scale that stays readable on the map: pale yellow, orange, dark red"""
    s = np.array([(255, 247, 200), (254, 200, 96), (240, 120, 40), (190, 30, 40), (90, 0, 40)], float); v = np.clip(np.asarray(v, float), 0, 1) * (len(s) - 1); i = np.minimum(v.astype(int), len(s) - 2); return s[i] + (s[i + 1] - s[i]) * (v - i)[..., None]


HEAT = {'sight': ('long_share', .5, 'share of views over 2,000 u', '%d %%', 100), 'longest': ('long_max', 6000, 'longest view from here, u', '%d', 1), 'vis': ('vis_share', .6, 'buildings and props possibly visible', '%d %%', 100), 'cover': ('dcov', 400, 'distance to cover, u', '%d', 1),
        'west': ('tw', 45, 'seconds on foot from the west base', '%d s', 1), 'east': ('te', 45, 'seconds on foot from the east base', '%d s', 1), 'front': (None, 1, 'who is there first; lines = first sight of the enemy', '', 1), 'tank': ('swept', 1, 'ground a tank hull covers', '', 1)}


def top(R, out, res=None, npz=None, heat=None, px=2400):
    import cv2
    L = R.L; g = ground(R, px, 2); a = np.asarray(g.im, np.float32); gy, gx = np.gradient(R.ground, R.cell); sh = np.clip(1 + .9 * (gx * .7 - gy * .7), .55, 1.35)[::-1]; sh = np.asarray(Image.fromarray(np.uint8(sh * 150)).resize((g.W, g.H), 2), np.float32)[..., None] / 150; a = a * .62 + 255 * .38; a *= sh; g.im = Image.fromarray(np.clip(a, 0, 255).astype('u1')); g.d = ImageDraw.Draw(g.im, 'RGBA')
    if heat and npz is not None:
        key, vmax, _, _, _ = HEAT[heat]
        if heat in ('cover', 'tank'): v = npz[key].astype(np.float32); c = 255 * np.ones(v.shape + (4,), np.float32); c[..., :3] = ramp(v / vmax) if heat == 'cover' else COL['tank']; c[..., 3] = np.where(v > 0, 150 if heat == 'cover' else 90, 0); ok = R.inb[::4, ::4][:v.shape[0], :v.shape[1]]; c[..., 3] *= ok
        else:
            pts = npz['vis_pts'] if heat == 'vis' else npz['pts']; sp = 360 if heat == 'vis' else 160
            if heat == 'front': tw, te = npz['tw'], npz['te']; d = np.clip(np.nan_to_num((te - tw), posinf=9, neginf=-9) / 8, -1, 1)[:, None]; col = np.where(d > 0, np.array(COL['west']) * d + 255 * (1 - d), np.array(COL['east']) * -d + 255 * (1 + d))
            else: col = ramp(np.nan_to_num(npz[key], posinf=vmax) / vmax)
            for p, c in zip(pts, col): g.poly(C.rot_box(p[:2], (sp, sp)), tuple(int(x) for x in c) + (170,))
        if heat in ('cover', 'tank'): h = Image.fromarray(np.clip(c[::-1], 0, 255).astype('u1'), 'RGBA').resize((g.W, g.H), 2); g.im.paste(h, (0, 0), h); g.d = ImageDraw.Draw(g.im, 'RGBA')
    k = 4; z = cv2.GaussianBlur(R.ground, (0, 0), 3)[::k, ::k]; lo, hi = int(z.min() // 40) * 40, int(z.max()) + 1
    for lv in range(lo, hi, 40):
        cs, _ = cv2.findContours((z >= lv).astype('u1'), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        for c in cs:
            q = c[:, 0].astype(float) * k * R.cell + (R.x0 + R.cell / 2, R.y0 + R.cell / 2)
            if len(q) < 24 or lv <= lo: continue
            q = np.stack([np.convolve(np.pad(q[:, i], 3, mode='wrap'), np.ones(7) / 7, 'valid') for i in (0, 1)], 1); edge = (q[:, 0] < R.x0 + 100) | (q[:, 0] > R.xs[-1] - 100) | (q[:, 1] < R.y0 + 100) | (q[:, 1] > R.ys[-1] - 100); m = np.flatnonzero(~edge)
            for s in np.split(m, np.flatnonzero(np.diff(m) > 1) + 1):
                if len(s) > 4: g.line(q[s], (96, 78, 52, 190 if lv % 200 == 0 else 100), 1.4 if lv % 200 == 0 else .7)
            if lv % 80 == 0 and len(m) > 90: g.text(q[m[len(m) // 3]], str(lv), 9, (96, 78, 52))
    for r in L['tank_routes'] if not heat else []: ln = r['line'] + ([r['line'][0]] if r.get('loop') else []); g.line(ln, COL['tank'] + (54,), 260, True)
    for r in L['roads'] if not heat else []:
        if r.get('tank'): g.line(r['line'], COL['tank'] + (54,), min(260, r.get('w', 300)), True)
    for t in R.items:
        if t['kind'] == 'tree': g.circle(t['at'], t['r'], (70, 100, 60, 110))
    for b in L['bridges']: w = b.get('w', 440); c = {'foot': (196, 160, 104), 'blown': (176, 120, 110)}.get(b.get('kind'), (188, 182, 170)); g.line(b['line'], (60, 56, 52), w, True); g.line(b['line'], c, w - (28 if w > 200 else 14), True)
    for r in L['river_parts']:
        c = {'quay': (70, 66, 62), 'steps': (240, 226, 150), 'weir': (240, 248, 255), 'bank': (110, 128, 70), 'pier': (120, 112, 104)}[r['kind']]
        if 'poly' in r: g.poly(r['poly'], c, (50, 46, 44), .8)
        elif r['kind'] == 'steps': g.line(r['line'], (60, 56, 40), r.get('w', 72) + 8, True); g.line(r['line'], c, r.get('w', 72) - 6, True)
        else: _lines(g, dict(r, t=r.get('w', 14)), c)
    for p in L['passages']: g.line(p['line'], (90, 50, 130), 2, dash=70)
    for w in L['hedges']: _lines(g, w, (64, 100, 48))
    for w in L['walls']: _lines(g, w, (52, 46, 44))
    for w in L['fences']: _lines(g, w, (120, 60, 60))
    for b in L['bollards']: [g.circle(q, 14, (30, 30, 30)) for q in C.resample(b['line'], b.get('gap', 120))[0]]
    for t in L['landmarks']: g.poly(C.poly_of(t), (232, 232, 226, 200), (60, 60, 60), 1.4)
    for t in L['railcars']: g.poly(C.poly_of(t), (110, 74, 60), (40, 30, 26))
    for t in L['cover']: g.poly(C.poly_of(t), (84, 88, 78), (30, 32, 28), .7)
    for t in L['props']: g.poly(C.poly_of(t), (120, 108, 88), (50, 44, 36), .7)
    for b in L['buildings']:
        p = C.poly_of(b)
        if C.is_ruin(b):
            g.poly(p, (120, 104, 92, 120), (120, 90, 80), .6)
            for r in sorted(b['ruin'].get('rubble', []), key=lambda r: r['h']): v = int(np.clip(118 + r['h'] * .7, 118, 225)); g.poly(r['poly'], (v, v - 12, v - 26), (90, 78, 66), .5)
            for w in b['ruin']['walls']: g.line(w['line'], (150, 40, 24) if w['h'] >= 170 else (196, 84, 40) if w['h'] >= 90 else (226, 150, 70), max(w.get('t', C.RUIN_T), 14), True)
            g.text(C.centroid(p), b['id'], 7, (60, 10, 0)); continue
        g.poly(p, COL['enter'] if b.get('enter') else COL['closed'], (44, 36, 32), 1.3); b.get('state') == 'damaged' and g.circle((b.get('damage', {}).get('holes') or [[*C.centroid(p), 40]])[0][:2], 44, (60, 40, 34), (220, 90, 30), 1.6)
        if len(p) == 4 and C.roof_kind(b, p) in ('gable', 'hip'): c, hl, hw, ax = C.obb(p); e = hl - (hw if C.roof_kind(b, p) == 'hip' else 0); g.line([c - ax * e, c + ax * e], (44, 36, 32, 130), .8)
        for q in b.get('doors') or []: g.circle(q[:2], 26, (250, 236, 120), (40, 30, 20), .6)
        if g.s / g.ss * min(np.ptp(p, 0)) > 34: g.text(C.centroid(p), str(int(b.get('h', 260))) + ('' if not b.get('upper') else ' ^'), 8, (30, 24, 20), halo=None)
    for c in L['canopies']: p = C.poly_of(c); g.poly(p, (236, 220, 170, 130), (90, 80, 50), 1)
    for r in L['tank_routes']: _arrows(g, r['line'] + ([r['line'][0]] if r.get('loop') else []), COL['tank'])
    for r in L['foot_routes']: g.line(r['line'], COL['foot'], 2.4, dash=90)
    if not heat and L.d.get('border'):
        g.line(L.d['border']['line'], (255, 255, 255, 220), 4.2); g.line(L.d['border']['line'], (200, 30, 40), 2.6, dash=70)
    if not heat:
        for f in L.flags:
            for q in f.get('spawns', []): g.circle(q['at'], 26, COL['west'] if q['side'] == 'w' else COL['east'], (255, 255, 255), .8)
        for q in L.d.get('crash', []): g.circle(q['at'], 70, (0, 0, 0, 0), (170, 60, 20), 1.6); g.text(q['at'], 'crash', 8, (150, 50, 20))
    if npz is not None and not heat:
        for n in npz['paths']:
            c = COL['west'] if n['a'] == 'west' else COL['east'] if n['a'] == 'east' else (40, 40, 40); g.line(n['p'], c + (170,), 1.3 if n['a'] in ('west', 'east') else 1.0, dash=None if n['a'] in ('west', 'east') else 60)
    if res:
        for c in (res.get('cover', {}).get('crossings', {}).get('over_limit') or [])[:12] if not heat else []: g.line([c['a'], c['b']], (230, 0, 90, 200), 3)
        if heat == 'front':
            for q in res['first_contacts'][:10]: g.line([q['west'], q['east']], (20, 20, 20, 210), 1.4); g.circle(q['west'], 5, COL['west'], px=True); g.circle(q['east'], 5, COL['east'], px=True); g.text(((q['west'][0] + q['east'][0]) / 2, (q['west'][1] + q['east'][1]) / 2), '%.1f s' % q['t_s'], 10, bold=True)
        if heat in ('sight', 'longest'):
            for q in res['sight']['longest'][:8]: g.line([q['a'], q['b']], (120, 0, 60, 200), 1.2); g.text(((q['a'][0] + q['b'][0]) / 2, (q['a'][1] + q['b'][1]) / 2), '%d' % q['u'], 9, (120, 0, 60))
    o = L.orbit; g.circle(o['c'], o['r'], line=(90, 90, 120, 200), w=1.5, dash=180); g.text((o['c'][0], o['c'][1] - o['r']), 'gunship orbit %d u, %d up' % (o['r'], o['h']), 10, (70, 70, 110))
    g.poly(L.boundary, None, (150, 20, 20), 2)
    for s, b in L.bases.items():
        c = COL.get(s, (60, 60, 60)); b.get('poly') and g.poly(b['poly'], c + (34,), c, 1.6)
        for q in b['spawns']: g.circle(q, 16, c)
        at = b.get('at') or np.mean(np.array(b['spawns'], float)[:, :2], 0); g.text(at, s.upper() + ' BASE', 15, c, True, dy=-26)
    for a, b in L.links:
        F = {f['id']: f['at'] for f in L.flags}
        if a in F and b in F:
            m = ((F[a][0] + F[b][0]) / 2, (F[a][1] + F[b][1]) / 2); g.line([F[a], F[b]], (30, 30, 34, 90), 1, dash=120); t = res and res['foot_s'].get('%s>%s' % (a, b)); g.text(m, '%d u' % math.dist(F[a], F[b]) + (', %.0f s' % t if t else ''), 10)
    for f in L.flags:
        g.poly(f['poly'], (255, 255, 255, 40), (20, 20, 20), 2.4) if 'poly' in f else g.circle(f['at'], f.get('r', 350), (255, 255, 255, 40), (20, 20, 20), 2.4); g.circle(f['at'], 13, (255, 255, 255), (20, 20, 20), 2, px=True); g.text(f['at'], f['id'], 15, bold=True, halo=None)
        n = [f.get('name', '')] + ([] if not res else ['west %s s, east %s s' % tuple('%.1f' % v if (v := res['foot_s'].get('%s>%s' % (s, f['id']))) is not None else '-' for s in ('west', 'east')), 'roof/cover from orbit %d %%' % round(100 * res['orbit_cover'][f['id']]['cover'])])
        for i, t in enumerate(n): g.text(f['at'], t, 12 if i == 0 else 9.5, bold=i == 0, dy=24 + 14 * i)
    for t in L['tank_parks']: g.poly(C.rot_box(t['at'], C.HULL[:2], t.get('yaw', 0)), COL['tank'], (40, 20, 0), 1.4); g.text(t['at'], 'tank', 9, dy=-14)
    for t in L['repair']: x, y = g.p(t['at']); r = 7 * g.ss; g.d.rectangle([x - r, y - r, x + r, y + r], fill=(255, 255, 255), outline=(30, 30, 30)); g.text(t['at'], '+', 13, (190, 30, 30), True, halo=None)
    for t in L['aa']: x, y = g.p(t['at']); r = 11 * g.ss; g.d.polygon([(x, y - r), (x - r, y + r * .8), (x + r, y + r * .8)], fill=(120, 40, 150), outline=(20, 0, 30)); g.text(t['at'], 'AA', 11, (90, 20, 120), True, dy=18)
    for t in L['racks']: x, y = g.p(t['at']); r = 6 * g.ss; g.d.polygon([(x, y - r), (x - r, y), (x, y + r), (x + r, y)], fill=(250, 210, 40), outline=(40, 30, 0))
    for t in L['landmarks']:
        c = C.centroid(C.poly_of(t)); inb = R.x0 < c[0] < R.xs[-1] and R.y0 < c[1] < R.ys[-1]; c = np.clip(c, (R.x0 + 500, R.y0 + 90), (R.xs[-1] - 500, R.ys[-1] - 90)); g.text(c, '%s, %d u high%s' % (t.get('name', t['id']), t['h'], '' if inb else ' (off the map)'), 11, bold=True)
    im = g.im.resize((g.W // 2, g.H // 2), 1); _frame(im, R, L, res, heat, g.s / g.ss).save(out); return out


def _lines(g, o, c):
    q, s = C.resample(o['line'], 16); ok = np.ones(len(q), bool)
    for h in o.get('gaps', []): a, _ = C.arc_at(o['line'], h); ok &= np.abs(s - a) > h[2] / 2.0
    for r in np.split(np.arange(len(q)), np.flatnonzero(np.diff(ok.astype(int))) + 1):
        if ok[r[0]] and len(r) > 1: g.line([q[r[0]]] + [p[:2] for p in o['line'][1:-1] if s[r[0]] < C.arc_at(o['line'], p)[0] < s[r[-1]]] + [q[r[-1]]], c, max(o['t'], 1.6 / g.s * g.ss), True)


def _arrows(g, ln, c):
    q, s = C.resample(ln, 24); g.line(ln, c, 2); d = np.gradient(q, axis=0)
    for i in range(20, len(q) - 5, 40): v = d[i] / max(1e-6, np.hypot(*d[i])); n = np.array([-v[1], v[0]]); g.poly([q[i] + v * 60, q[i] - v * 30 + n * 45, q[i] - v * 30 - n * 45], c)


def _frame(im, R, L, res, heat, s):
    """title strip, legend, scale bar"""
    W, H = im.size; pad = 250; o = Image.new('RGB', (W + pad, H + 64), (250, 249, 246)); o.paste(im, (0, 64)); d = ImageDraw.Draw(o); d.text((16, 12), L.name, font=font(26, True), fill=(20, 20, 24)); t = 'play area %d x %d u' % tuple(np.ptp(L.boundary, 0))
    if heat: t += '   |   ' + HEAT[heat][2]
    if res: c = res['score']; t += '   |   hard checks %d of %d, advice %d of %d   |   simulated' % (c['hard_passed'], c['hard'], c['advice_passed'], c['advice'])
    d.text((16 + d.textlength(L.name, font=font(26, True)) + 24, 22), t, font=font(16), fill=(70, 70, 76)); x = W + 16; y = 84; f = font(14)
    d.text((x, y), 'N', font=font(20, True), fill=(20, 20, 20), anchor='la'); d.line([x + 34, y + 24, x + 34, y + 2], fill=(20, 20, 20), width=3); d.polygon([(x + 34, y - 6), (x + 28, y + 6), (x + 40, y + 6)], fill=(20, 20, 20)); y += 40; n = 1000 * s; d.line([x, y, x + n, y], fill=(20, 20, 20), width=4); d.text((x, y + 6), '1,000 u = 4.4 s on foot', font=f, fill=(40, 40, 40)); y += 44
    if heat and heat not in ('front', 'tank'):
        k = HEAT[heat]
        for i in range(180): d.line([x + i, y, x + i, y + 16], fill=tuple(int(v) for v in ramp(i / 179)))
        d.text((x, y + 20), '0', font=f, fill=(40, 40, 40)); d.text((x + 180, y + 20), (k[3] % (k[1] * k[4])) + '+', font=f, fill=(40, 40, 40), anchor='ra'); y += 56
    if heat == 'front': [d.rectangle([x + 100 * i, y, x + 100 * i + 16, y + 16], fill=COL[k]) or d.text((x + 100 * i + 22, y), k + ' first', font=f, fill=(40, 40, 40)) for i, k in enumerate(('west', 'east'))]; y += 40
    rows = [('box', COL['enter'], 'building, enterable (eave height)'), ('box', COL['closed'], 'building, closed'), ('dot', (60, 40, 34), 'damaged roof'), ('line', (150, 40, 24), 'ruin wall 170 u +'), ('line', (196, 84, 40), 'ruin wall 90-169 u'), ('line', (226, 150, 70), 'ruin wall under 90 u'), ('box', (168, 156, 142), 'rubble, lighter = higher'), ('box', (196, 160, 104), 'foot bridge'), ('box', (176, 120, 110), 'blown bridge'), ('box', (240, 226, 150), 'steps to the water'), ('dot', (250, 236, 120), 'door;  ^ = upper windows'), ('box', (236, 220, 170), 'roof without walls'), ('line', (52, 46, 44), 'wall'), ('line', (64, 100, 48), 'hedge'), ('line', (120, 60, 60), 'fence (see-through)'), ('box', (84, 88, 78), 'cover piece'), ('box', (110, 74, 60), 'rail wagon'),
            ('line', COL['tank'], 'tank lane (260 u band)'), ('line', COL['foot'], 'foot route from the JSON'), ('line', COL['west'], 'quickest way, west'), ('line', COL['east'], 'quickest way, east'), ('line', (230, 0, 90), 'open crossing over 350 u'), ('line', (200, 30, 40), 'border'), ('dot', COL['west'], 'deploy point, west'), ('dot', COL['east'], 'deploy point, east'), ('line', (90, 50, 130), 'cellar, tunnel, culvert'), ('dot', (120, 40, 150), 'AA gun'), ('dot', (250, 210, 40), 'launcher rack'), ('box', (255, 255, 255), 'repair'), ('line', (150, 20, 20), 'play line'), ('line', (120, 96, 62), 'contour, every 40 u')]
    for k, c, n in rows:
        if k == 'box': d.rectangle([x, y + 2, x + 20, y + 16], fill=c, outline=(40, 40, 40))
        elif k == 'dot': d.ellipse([x + 3, y + 2, x + 17, y + 16], fill=c, outline=(40, 40, 40))
        else: d.line([x, y + 9, x + 20, y + 9], fill=c, width=4)
        d.text((x + 28, y), n, font=font(13), fill=(40, 40, 40)); y += 22
    if res and any(c['hard'] and not c['ok'] for c in res['checks']):
        y += 12; d.text((x, y), 'Hard checks failing', font=font(14, True), fill=(150, 20, 20)); y += 22
        for c in [c for c in res['checks'] if c['hard'] and not c['ok']][:14]: d.text((x, y), c['id'], font=font(13), fill=(60, 40, 40)); y += 18
    return o


# ------------------------------------------------------------------ 3D
class Mesh:
    def __init__(self): self.v = []

    def tri(self, T, c, n=None):
        """T: (k, 3, 3) corners counter-clockwise from outside"""
        T = np.asarray(T, float).reshape(-1, 3, 3)
        if n is None: n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        n = np.broadcast_to(np.asarray(n, float).reshape(-1, 1, 3), T.shape); self.v.append(np.concatenate([T, n, np.broadcast_to(np.asarray(c, float) / 255, T.shape)], -1).reshape(-1, 9).astype('f4'))

    def quad(self, a, b, c, d, col): self.tri([[a, b, c], [a, c, d]], col)

    def prism(self, p, z0, z1, col, top=None):
        """z0, z1: numbers or one per corner"""
        p = np.asarray(p, float); p = p if C.area(p) > 0 else p[::-1]; n = len(p); z0 = np.broadcast_to(np.asarray(z0, float), n); z1 = np.broadcast_to(np.asarray(z1, float), n)
        for i in range(n): j = (i + 1) % n; self.quad((*p[i], z0[i]), (*p[j], z0[j]), (*p[j], z1[j]), (*p[i], z1[i]), col)
        for a, b, c in ears(p): self.tri([[(*p[a], z1[a]), (*p[b], z1[b]), (*p[c], z1[c])]], col if top is None else top)

    def box(self, at, size, yaw, z0, z1, col, top=None): self.prism(C.rot_box(at, size, yaw), z0, z1, col, top)

    def data(self): return np.concatenate(self.v) if self.v else np.zeros((0, 9), 'f4')


def ears(p):
    """triangles of a simple counter-clockwise polygon"""
    i = list(range(len(p))); out = []; cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); guard = 0
    while len(i) > 3 and guard < 2000:
        guard += 1
        for k in range(len(i)):
            a, b, c = i[k - 1], i[k], i[(k + 1) % len(i)]
            if cr(p[a], p[b], p[c]) > 1e-9 and not any(q not in (a, b, c) and cr(p[a], p[b], p[q]) >= 0 and cr(p[b], p[c], p[q]) >= 0 and cr(p[c], p[a], p[q]) >= 0 for q in i): out.append((a, b, c)); i.pop(k); break
        else: i.pop(0)
    return out + [tuple(i)] if len(i) == 3 else out


def _house(m, b, p, z, rng):
    p = p if C.area(p) > 0 else p[::-1]; h = float(b.get('h', 260)); e = bool(b.get('enter')); kind = C.roof_kind(b, p); base = np.array((214, 200, 178) if e else (178, 174, 168)) + rng.uniform(-10, 10); roof = np.array((150, 92, 74) if e else (122, 112, 108)) + rng.uniform(-10, 10); z1 = z + h
    n = len(p)
    for i in range(n): j = (i + 1) % n; m.quad((*p[i], z - 60), (*p[j], z - 60), (*p[j], z1), (*p[i], z1), base)
    if kind in ('gable', 'hip') and n == 4:
        c, hl, hw, ax = C.obb(p); w = np.array([-ax[1], ax[0]]); rg = C.roof_ridge(b, p); o = 14.0; dz = rg * o / hw; q = lambda u, v, zz: (*(c + ax * u + w * v), zz); r = hl - hw if kind == 'hip' else hl + o; L, Wd = hl + o, hw + o
        for s in (1, -1):
            a = [q(-L * s, -Wd * s, z1 - dz), q(L * s, -Wd * s, z1 - dz), q(r * s, 0, z1 + rg), q(-r * s, 0, z1 + rg)]; m.quad(*a, roof); m.quad(*[(x, y, zz - 6) for x, y, zz in a[::-1]], roof * .5)
            if kind == 'hip': m.tri([[q(L * s, -Wd * s, z1 - dz), q(L * s, Wd * s, z1 - dz), q(r * s, 0, z1 + rg)]], roof)
            else: m.tri([[q(hl * s, -hw * s, z1), q(hl * s, hw * s, z1), q(hl * s, 0, z1 + rg)]], base)
    elif kind != 'none':
        zz = z1 + (0 if kind == 'flat' else .6 * C.roof_ridge(b, p)); m.prism(p, z1 - 1, zz + .5, base, roof) if zz > z1 else [m.tri([[(*p[a], z1), (*p[b_], z1), (*p[c], z1)]], roof) for a, b_, c in ears(p)]
    ring = np.vstack([p, p[:1]]); s0 = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]; doors = [(C.arc_at(ring, d)[0], d[2] if len(d) > 2 else 56) for d in b.get('doors') or []]; dark = (52, 54, 60)
    def pane(s, w, a, c_, col, off=2.0):
        i = min(n - 1, int(np.searchsorted(s0, s, 'right')) - 1); u = (ring[i + 1] - ring[i]) / max(1e-6, s0[i + 1] - s0[i]); k = np.array([u[1], -u[0]]) * off; x = ring[i] + u * (s - s0[i]) + k; m.quad((*(x - u * w / 2), z + a), (*(x + u * w / 2), z + a), (*(x + u * w / 2), z + c_), (*(x - u * w / 2), z + c_), col)
    for s, w in doors: pane(s, w + 14, 0, 111, (110, 74, 48)); pane(s, w, 0, 104, (24, 22, 22), 3)
    for i in range(n):                               # windows give the eye a scale: one per 176 u and storey of 144 u
        ln = s0[i + 1] - s0[i]; k = int(ln // 150)
        for t in (np.arange(k) + .5) / max(1, k):
            for f in range(max(1, int(h // 140))):
                s = s0[i] + t * ln
                if f or not any(abs(s - d) < w / 2 + 34 for d, w in doors): pane(s, 48, 44 + 144 * f, 104 + 144 * f, dark)


def _ruin(m, b, z, rng):
    """a burnt-out shell: wall pieces with a broken crest (looks only: the measured height is the piece's own), rubble in steps with loose stones"""
    base = np.array((168, 156, 140)) + rng.uniform(-12, 8); soot = np.array((92, 84, 78))
    for w in b['ruin']['walls']:
        q, s = C.resample(w['line'], 26); g = np.gradient(q, axis=0); g /= np.maximum(np.hypot(*g.T), 1e-6)[:, None]; t = w.get('t', C.RUIN_T) / 2; n = np.stack([-g[:, 1], g[:, 0]], 1) * t; h = float(w['h'])
        for i in range(len(q) - 1):
            p = [q[i] - n[i], q[i + 1] - n[i + 1], q[i + 1] + n[i + 1], q[i] + n[i]]; j = rng.uniform(-14, 10, 2) if h > 60 else rng.uniform(-4, 4, 2); a, c = h + j[0], h + j[1]; k = max(20, h * .55); m.prism(p, z - 60, z + k, base * rng.uniform(.94, 1.03)); m.prism(p, z + k, [z + a, z + c, z + c, z + a], base * .5 + soot * .5 if h > 90 else base * .9)
        L_ = s[-1]
        if h >= 170 and L_ > 90: mid = (len(q) - 1) // 2; [m.box(q[mid] + sg * n[mid] / t * (t + 1), (46, 3), math.degrees(math.atan2(g[mid, 1], g[mid, 0])), z + 60, z + 116, (40, 36, 34)) for sg in (-1, 1)]
    for r in sorted(b['ruin'].get('rubble', []), key=lambda r: r['h']):
        p = C.poly_of(r); c = np.array((142, 128, 114)) * rng.uniform(.88, 1.06); m.prism(p, z - 30, z + r['h'], c); a, d = p.min(0), p.max(0)
        for _ in range(int(min(40, C.area(p) and abs(C.area(p)) / 900))):
            x = rng.uniform(a, d)
            if C.inside(x[:1], x[1:], p)[0]: v = rng.uniform(8, 24); m.box(x, (v * 1.5, v), rng.uniform(0, 180), z + r['h'] - 6, z + r['h'] + v * .3, c * rng.uniform(.75, 1.15))


def _ribbon(m, R, o, col, base=-20):
    q, s = C.resample(o['line'], 48); ok = np.ones(len(q) - 1, bool); mid = (s[1:] + s[:-1]) / 2
    for h in o.get('gaps', []): a, _ = C.arc_at(o['line'], h); ok &= np.abs(mid - a) > h[2] / 2.0
    g = np.gradient(q, axis=0); g /= np.maximum(np.hypot(*g.T), 1e-6)[:, None]; n = np.stack([-g[:, 1], g[:, 0]], 1) * max(o['t'], 8) / 2; z = R.height(q[:, 0], q[:, 1])
    for i in np.flatnonzero(ok): m.prism([q[i] - n[i], q[i + 1] - n[i + 1], q[i + 1] + n[i + 1], q[i] + n[i]], np.array([z[i], z[i + 1], z[i + 1], z[i]]) + base, np.array([z[i], z[i + 1], z[i + 1], z[i]]) + o['h'], col)


ICO = None


def _blob(m, c, r, rz, col):
    global ICO
    if ICO is None:
        t = (1 + 5 ** .5) / 2; v = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]) / math.hypot(1, t); f = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
        T = v[f]; a, b, d = T[:, 0], T[:, 1], T[:, 2]; k = lambda x: x / np.linalg.norm(x, axis=1)[:, None]; ab, bd, da = k(a + b), k(b + d), k(d + a); ICO = np.concatenate([np.stack(x, 1) for x in ((a, ab, da), (ab, b, bd), (da, bd, d), (ab, bd, da))])
    m.tri(ICO * (r, r, rz) + np.asarray(c, float), col)


def man(m, x, y, z, col): m.box((x, y), (20, 28), 0, z, z + 34, np.array(col) * .7); m.box((x, y), (22, 32), 0, z + 34, z + 58, col); m.box((x, y), (14, 14), 0, z + 59, z + 72, (196, 160, 132))


def _river(m, R, L):
    """quay faces with a coping, stairs step by step, the weir crest with white water, railing posts of foot bridges, bars at the torn edges: looks only, the measured shape is in the raster"""
    P = L['river_parts']; ST = [(np.array(r['line'], float), r.get('w', 72)) for r in P if r['kind'] == 'steps']; stone = np.array((166, 158, 142))
    def ribbon(ln, t, z0, z1, col, off=0, skip=None, jit=0):
        q, s = C.resample(ln, 24); g = np.gradient(q, axis=0); g /= np.maximum(np.hypot(*g.T), 1e-6)[:, None]; n = np.stack([-g[:, 1], g[:, 0]], 1)
        for i in range(len(q) - 1):
            c = (q[i] + q[i + 1]) / 2
            if skip and skip(c): continue
            a, b = off - t / 2, off + t / 2; m.prism([q[i] + n[i] * a, q[i + 1] + n[i + 1] * a, q[i + 1] + n[i + 1] * b, q[i] + n[i] * b], z0, z1, np.array(col) * (1 - jit * ((i * 7) % 5) / 40))
    for r in P:
        if r['kind'] == 'quay' and not r.get('culvert'):
            sk = lambda c: any(C.line_dist(c[:1], c[1:], l)[0][0] < w / 2 + 6 for l, w in ST); ribbon(r['line'], 40, r['z0'] - 10, r['z1'] - 6, stone, skip=sk, jit=1); ribbon(r['line'], 48, r['z1'] - 6, r['z1'] + 3, stone * 1.12, skip=sk)
        elif r.get('culvert'): c = np.array(r['line'], float).mean(0); u = np.diff(np.array(r['line'], float), axis=0)[0]; m.box(c, (62, 52), math.degrees(math.atan2(u[1], u[0])), -62, -26, (22, 22, 24)); m.box(c, (74, 50), math.degrees(math.atan2(u[1], u[0])), -26, -18, stone * 1.1)
        elif r['kind'] == 'steps':
            a, b = np.array(r['line'][0], float), np.array(r['line'][-1], float); u = b - a; N = float(np.hypot(*u)); u /= N; n = np.array([-u[1], u[0]]); k = max(2, round((r['z1'] - r['z0']) / 11)); w = r.get('w', 72) / 2
            for i in range(k): m.prism([a + u * (N * i / k) - n * w, a + u * N - n * w, a + u * N + n * w, a + u * (N * i / k) + n * w], r['z0'] - 10, r['z0'] + (r['z1'] - r['z0']) * (i + 1) / k, stone * (.95 + .1 * (i % 2)))
            for sg in (-1, 1): m.prism([a + n * sg * w, b + n * sg * w, b + n * sg * (w + 14), a + n * sg * (w + 14)], r['z0'] - 10, r['z1'] + 4, stone * .9)
        elif r['kind'] == 'weir' and 'line' in r:
            q, s = C.resample(r['line'], 24); G = [C.arc_at(r['line'], g)[0] for g in r.get('gaps', [])]; W_ = [g[2] / 2 for g in r.get('gaps', [])]; ho = lambda c: any(abs(C.line_dist(c[:1], c[1:], np.array(r['line'], float))[1][0] - a) < h for a, h in zip(G, W_)); ribbon(r['line'], r.get('w', 48), r['z0'] - 10, r['z1'], stone * .8, skip=ho); ribbon(r['line'], r.get('w', 48) + 6, r['z1'] - 2, r['z1'] + 1, (226, 238, 244), skip=ho)
            for sg in (-1, 1): z = float(R.at(R.water, *(q[len(q) // 3] + sg * 60 * np.array([-(q[1] - q[0])[1], (q[1] - q[0])[0]]) / 24))); z == z and z < r['z1'] - 6 and ribbon(r['line'], 34, z - 4, z + 2, (214, 230, 238), off=sg * (r.get('w', 48) / 2 + 16))
    for t in R.items:
        if t['kind'] != 'bridge': continue
        o = t['o']; q, s = C.resample(t['line'], 56); zz = np.interp(s, np.linspace(0, s[-1], len(t['zz'])), t['zz']); g = np.gradient(q, axis=0); g /= np.hypot(*g.T)[:, None]; n = np.stack([-g[:, 1], g[:, 0]], 1)
        if o.get('kind') == 'foot': [m.box(q[i] + sg * n[i] * (t['hw'] - 7), (6, 6), 0, zz[i], zz[i] + o.get('parapet', 40), (110, 106, 100)) for i in range(len(q)) for sg in (-1, 1)]
        if o.get('kind') == 'blown' and o.get('parapet'):
            e = -1 if o['id'].endswith('_w') else 0; d = g[e] * (1 if e else -1); rng = np.random.default_rng(3)
            for a in np.arange(-t['hw'] + 12, t['hw'], 22): m.prism([q[e] + n[e] * a, q[e] + n[e] * (a + 4), q[e] + n[e] * (a + 4 + rng.uniform(-8, 8)) + d * rng.uniform(20, 52), q[e] + n[e] * a + d * 24], zz[e] - 14, zz[e] - 10, (92, 60, 44))


def scene(R, air=False):
    L = R.L; m = Mesh(); rng = np.random.default_rng(5); _river(m, R, L)
    for t in R.items:
        k, o, z, h = t['kind'], t['o'], t.get('z', 0), t.get('h', 0)
        if k == 'building':
            _house(m, o, t['poly'], z, rng)
            if o.get('state') == 'damaged':
                for x, y, r in o.get('damage', {}).get('holes', []): zz = z + h + float(C.roof_rise(o, t['poly'], np.array([x], float), np.array([y], float))[0]); m.box((x, y), (r * 1.7, r * 1.5), o.get('yaw', 0) + 12, zz - 60, zz + 9, (46, 40, 38)); [m.box((x + a, y), (7, r * 1.6), o.get('yaw', 0) + 12, zz + 4, zz + 16, (70, 54, 44)) for a in (-r * .5, 0, r * .5)]
        elif k == 'ruin': _ruin(m, o, z, rng)
        elif k == 'pier': m.prism(t['poly'], z - 20, z + h, (150, 142, 128))
        elif k == 'canopy':
            m.prism(t['poly'], z, t['top'], (150, 128, 96)); p = t['poly']; [m.box(q * .94 + C.centroid(p) * .06, (12, 12), 0, float(R.height(*q)) - 10, z, (96, 78, 60)) for q in p]
        elif k == 'bridge':
            q, s = C.resample(t['line'], 64); zz = np.interp(s, np.linspace(0, s[-1], len(t['zz'])), t['zz']); g = np.gradient(q, axis=0); g /= np.hypot(*g.T)[:, None]; n = np.stack([-g[:, 1], g[:, 0]], 1); hw = t['hw']; ph = o.get('parapet', 44)
            for i in range(len(q) - 1):
                Z = np.array([zz[i], zz[i + 1], zz[i + 1], zz[i]]); m.prism([q[i] - n[i] * hw, q[i + 1] - n[i + 1] * hw, q[i + 1] + n[i + 1] * hw, q[i] + n[i] * hw], Z - o.get('thick', 24), Z, {'foot': (150, 122, 86), 'blown': (158, 154, 148)}.get(o.get('kind'), (168, 160, 146)))
                for sg in (-1, 1): a, b = sorted((sg * (hw - 14), sg * hw)); ph and m.prism([q[i] + n[i] * a, q[i + 1] + n[i + 1] * a, q[i + 1] + n[i + 1] * b, q[i] + n[i] * b], Z + (ph - 7 if o.get('kind') == 'foot' else 0), Z + ph, (150, 142, 128))
                if i % 5 == 2 and not any(r['kind'] == 'pier' and r.get('bridge') == o['id'] for r in L['river_parts']): gz = float(R.at(R.ground, *q[i])); gz < zz[i] - 60 and m.prism(C.rot_box(q[i], (60, hw * 1.7), math.degrees(math.atan2(g[i, 1], g[i, 0]))), gz - 40, zz[i] - 20, (150, 142, 128))
        elif k == 'tree':
            x, y = t['at']; r = t['r']; m.box((x, y), (20, 20), 0, z - 20, z + .5 * h, (92, 74, 58)); c = np.array((96, 116, 70)) + rng.uniform(-12, 12, 3) * (1, 1, .5)
            for a in range(3): u = rng.uniform(-.35, .35, 2) * r; _blob(m, (x + u[0], y + u[1], z + h * (.58 + .12 * a)), r * .72, h * .24, c)
        elif k == 'bollards': [m.box(q, (16, 16), 0, float(R.height(*q)) - 10, float(R.height(*q)) + 48, (190, 180, 160)) for q in t['pts']]
        elif 'line' in t: _ribbon(m, R, o, {'walls': (170, 160, 146), 'hedges': (84, 106, 62), 'fences': (128, 116, 104)}.get(k, (140, 130, 110)))
        elif k == 'railcars': m.box(o['at'], o['size'], o.get('yaw', 0), z + 36, z + h, (124, 78, 62), (100, 92, 86)); m.box(o['at'], (o['size'][0] * .9, o['size'][1] * .6), o.get('yaw', 0), z, z + 36, (50, 46, 44))
        elif k == 'landmarks': _landmark(m, t, o, z, h)
        else: m.prism(t['poly'], z - 12, z + h, {'cover': (126, 124, 104)}.get(k, (152, 132, 104)))
    H = lambda q: float(R.height(q[0], q[1]))
    for f in L.flags:
        x, y = f['at']; z = H((x, y)); m.box((x, y), (8, 8), 0, z, z + 330, (220, 220, 220)); m.box((x + 62, y), (116, 3), 0, z + 250, z + 326, (236, 232, 220)); [man(m, x + 130 * math.cos(a), y + 130 * math.sin(a), H((x + 130 * math.cos(a), y + 130 * math.sin(a))), (110, 112, 80)) for a in (.6, 2.4, 4.1)]
    for s, b in L.bases.items():
        for q in b['spawns']: man(m, q[0], q[1], H(q), (96, 112, 78) if s == 'west' else (150, 124, 84))
    for t in L['tank_parks']:
        z = H(t['at']); yw = t.get('yaw', 0); u = np.array([math.cos(math.radians(yw)), math.sin(math.radians(yw))]); c = np.array((92, 102, 72) if t.get('side') == 'west' else (130, 116, 80)); a = np.array(t['at'], float); m.box(a, (300, 146), yw, z + 10, z + 66, c); m.box(a - u * 10, (130, 104), yw, z + 66, z + 105, c * 1.08); m.box(a + u * 150, (220, 12), yw, z + 82, z + 94, c * .8)
    for t in L['aa']:
        z = H(t['at']); a = np.array(t['at'], float); m.box(a, (110, 70), 0, z, z + 50, (90, 96, 76))
        for o in (-14, 14): q = [(a[0] - 10, a[1] + o - 4), (a[0] + 130, a[1] + o - 4), (a[0] + 130, a[1] + o + 4), (a[0] - 10, a[1] + o + 4)]; m.prism(q, [z + 56, z + 140, z + 140, z + 56], [z + 64, z + 148, z + 148, z + 64], (60, 62, 58))
    for t in L['racks']: m.box(t['at'], (60, 20), t.get('yaw', 0), H(t['at']), H(t['at']) + 56, (206, 176, 60))
    if air:                                        # orbit line and an aircraft of the drawn span
        P = L.orbit_points(180)
        for a, b in zip(P, np.roll(P, -1, 0)): m.box((a[:2] + b[:2]) / 2, (math.dist(a, b) * .55, 14), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), a[2] - 6, a[2] + 6, (70, 80, 130))
        a = P[23]; d = math.radians(23 * 2 + 90); yw = math.degrees(d); u = np.array([math.cos(d), math.sin(d)]); c = (88, 92, 96); m.box(a[:2], (720, 90), yw, a[2] - 45, a[2] + 45, c); m.box(a[:2] + u * 40, (120, 955), yw, a[2] + 40, a[2] + 56, c); m.box(a[:2] - u * 325, (70, 360), yw, a[2] + 30, a[2] + 42, c); m.box(a[:2] - u * 325, (90, 14), yw, a[2] + 40, a[2] + 190, c)
    return m.data()


def _landmark(m, t, o, z, h):
    p = t['poly']; c = C.centroid(p); r = float(np.hypot(*(p - c).T).max()); k = o.get('shape', 'box'); col = tuple(o.get('color', (236, 236, 230) if k == 'cone' else (164, 156, 146)))
    if k == 'cone':
        a = np.linspace(0, 2 * math.pi, 41); w = 1 + .05 * np.sin(a * 5); q = np.stack([c[0] + r * w * np.cos(a), c[1] + r * w * np.sin(a)], 1)
        for i in range(40): m.tri([[(*q[i], z - 40), (*q[i + 1], z - 40), (*c, z + h)]], col)
    elif k == 'crane':                              # tower crane: mast, long jib, short counter jib with its weight
        a = math.radians(o.get('jib', 0)); u = np.array([math.cos(a), math.sin(a)]); ye = (206, 168, 60); y_ = o.get('jib', 0); m.box(c, (110, 110), 0, z - 20, z + 24, (150, 146, 140)); [m.box(c + (x, y), (8, 8), 0, z, z + h, ye) for x in (-20, 20) for y in (-20, 20)]; [m.box(c, (48, 48), 0, z + q, z + q + 6, ye) for q in range(40, int(h), 60)]; m.box(c + u * 190, (460, 26), y_, z + h - 40, z + h - 18, ye); m.box(c - u * 80, (160, 26), y_, z + h - 40, z + h - 24, ye); m.box(c - u * 130, (60, 40), y_, z + h - 90, z + h - 30, (140, 138, 134)); m.box(c + u * 300, (4, 4), 0, z + 190, z + h - 40, (60, 60, 60)); m.box(c + u * 300, (90, 60), y_, z + 150, z + 190, (170, 120, 90))
    elif k == 'headframe':                         # mine winding tower: four legs, two raking struts, two wheels
        w = r * .5
        for x, y in ((-w, -w), (w, -w), (w, w), (-w, w)): m.box(c + (x, y), (26, 26), 0, z - 20, z + h, (120, 74, 60))
        for f in (.25, .5, .75, 1): m.box(c, (2 * w + 26, 2 * w + 26), 0, z + h * f - 14, z + h * f, (128, 84, 68))
        for s in (-w, w): m.prism([(c[0] + w, c[1] + s - 12), (c[0] + 3.2 * w, c[1] + s - 12), (c[0] + 3.2 * w, c[1] + s + 12), (c[0] + w, c[1] + s + 12)], [z + h - 60, z - 30, z - 30, z + h - 60], [z + h, z + 30, z + 30, z + h], (120, 74, 60)); _blob(m, (c[0], c[1] + s * .5, z + h + 60), 70, 70, (90, 60, 50))
    elif k == 'church':
        cc, hl, hw, ax = C.obb(p); s = 2 * hw; tw = cc - ax * (hl - hw); n = cc + ax * hw; yw = math.degrees(math.atan2(ax[1], ax[0])); _house(m, dict(h=h * .32, ridge=h * .22), C.rot_box(n, (2 * hl - s, 2 * hw * .92), yw), z, np.random.default_rng(1)); m.box(tw, (s, s), yw, z - 40, z + h * .62, (206, 194, 172)); q = C.rot_box(tw, (s + 20, s + 20), yw)
        for i in range(4): m.tri([[(*q[i], z + h * .62), (*q[(i + 1) % 4], z + h * .62), (*tw, z + h)]], (84, 92, 96))
    elif k == 'tower':
        m.prism(p, z - 40, z + h * .86, col); q = c + (p - c) * 1.25; m.prism(q, z + h * .86, z + h, np.array(col) * .8)
    else: m.prism(p, z - 40, z + h, col)


VS = '''#version 330
in vec3 p; in vec3 n; in vec3 c; uniform mat4 mvp; out vec3 P,N,Col; void main(){ P=p;N=n;Col=c; gl_Position=mvp*vec4(p,1); }'''
FS = '''#version 330
in vec3 P,N,Col; layout(location=0) out vec4 o; layout(location=1) out vec4 g; uniform sampler2D alb; uniform sampler2DShadow sm; uniform mat4 lm; uniform vec3 sun,eye,fogc; uniform vec4 ext; uniform int mode; uniform float fogd; uniform int plan; uniform vec4 fa,fb,heap; uniform vec3 hlit,hshade; uniform float hhaze;
float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);} float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
void main(){ vec3 n=normalize(N),v=normalize(eye-P); if(mode==0&&dot(n,v)<0.) n=-n; vec3 a=Col;
 if(mode==1){ vec2 uv=(P.xy-ext.xy)/ext.zw; vec3 out_=vec3(.52,.55,.42); vec2 e=smoothstep(vec2(-.004),vec2(.002),uv)*smoothstep(vec2(-.004),vec2(.002),1.-uv); a=mix(out_,texture(alb,clamp(uv,0.,1.)).rgb,e.x*e.y); a*=.93+.14*vn(P.xy/37.)*vn(P.xy/9.)+.06*vn(P.xy/170.); a=mix(a,vec3(.50,.45,.38)*(.85+.3*vn(P.xy/21.)),smoothstep(.12,.32,1.-n.z)); }
 if(mode==1&&plan==1&&a.g>a.r*1.02) a*=vec3(.66,.62,.52);
 if(mode==0) a*=.95+.1*vn(vec2(P.x+P.y,P.z*1.4)/21.);
 a=pow(a,vec3(2.2)); vec4 q=lm*vec4(P+n*5.,1); vec3 s=q.xyz/q.w*.5+.5; float lit=0.; if(all(greaterThan(s,vec3(0)))&&all(lessThan(s,vec3(1)))){ for(int i=-1;i<2;i++)for(int j=-1;j<2;j++) lit+=texture(sm,vec3(s.xy+vec2(i,j)/6144.,s.z-.0006)); lit/=9.; } else lit=1.;
 float d=max(dot(n,sun),0.)*lit; vec3 amb=mix(vec3(.20,.19,.17),vec3(.42,.47,.55),n.z*.5+.5); vec3 c=a*(amb+d*vec3(1.75,1.62,1.38));
 if(mode==2){ float f=pow(1.-max(dot(n,v),0.),4.); c=mix(a*.7,vec3(.55,.62,.70),.12+.7*f)+pow(max(dot(reflect(-sun,n),v),0.),120.)*lit; }
 float w=length(eye-P);
 if(plan==0) c=mix(c,pow(fogc,vec3(2.2)),1.-exp(-pow(w/fogd,1.4)));
 else { float oc=clamp(.62+.38*n.z,0.,1.); c=mode==2?mix(a*.7,vec3(.36,.42,.46),.15+.6*pow(1.-max(dot(n,v),0.),4.)):a*(vec3(.98,1.02,1.06)*oc*.92+max(dot(n,sun),0.)*mix(.5,1.,lit)*vec3(.22,.21,.19)); c*=mix(.82,1.,lit); vec3 F=pow(fogc,vec3(2.2)); float d2=length(P.xy-heap.xy);
  if(d2<heap.z*1.06&&P.z>-30.){ float an=atan(P.y-heap.y,P.x-heap.x); float gu=smoothstep(.45,.95,vn(vec2(an*22.,P.z/900.)))*.55+smoothstep(.62,.95,vn(vec2(an*61.,P.z/300.)))*.25; float be=smoothstep(.0,.12,abs(fract(P.z/600.+.08*vn(vec2(an*6.,1.)))-.5)-.36)*.35; float sd=smoothstep(-.35,.55,dot(normalize(vec2(P.x-heap.x,P.y-heap.y)),normalize(vec2(-1.,-.12)))); c=mix(pow(hlit,vec3(2.2)),pow(hshade,vec3(2.2)),clamp((1.-sd)*.9+gu*.7+be,0.,1.)); c=mix(c,F,hhaze); }
  else { float o1=fa.z*pow(clamp((w-fa.x)/(fa.y-fa.x),0.,1.),fa.w),o2=fb.z*pow(clamp((w-fb.x)/(fb.y-fb.x),0.,1.),fb.w); c=mix(c,F,1.-(1.-o1)*(1.-o2)); } } o=vec4(c,1); g=vec4(n,w); }'''
POST = '''#version 330
in vec2 uv; out vec4 o; uniform sampler2D c,g; uniform vec2 px; uniform float f; uniform mat3 cam; uniform vec2 tn; uniform vec3 fogc; uniform int plan; uniform vec3 bank,top; uniform vec2 bdir;
float h1(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);} float vn1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
vec3 ray(vec2 u){ vec2 q=(u*2.-1.)*tn; return cam*vec3(q,-1.); }
void main(){ vec4 G=texture(g,uv); vec3 col=texture(c,uv).rgb;
 if(G.w<=0.){ vec3 r=normalize(ray(uv)); float t=clamp(r.z*2.2,0.,1.); col=pow(mix(fogc,vec3(.44,.56,.70),pow(t,.6)),vec3(2.2));
  if(plan==1){ float el=asin(clamp(r.z,-1.,1.))*57.3,az=atan(r.y,r.x); float cl=vn1(vec2(az*5.,el*.10))*.6+vn1(vec2(az*13.,el*.3))*.4; vec3 s=mix(fogc,top,smoothstep(0.,40.,el))*(.93+.12*cl); float b=smoothstep(.45,.93,dot(normalize(r.xy),bdir))*smoothstep(34.+10.*(cl-.5),19.+10.*(cl-.5),el); col=pow(mix(s,bank*(.96+.08*cl),b),vec3(2.2)); } }
 else { float ao=0.,z=G.w; vec3 P=normalize(ray(uv))*z; float a0=fract(sin(dot(gl_FragCoord.xy,vec2(12.9,78.2)))*43758.5)*6.28; for(int i=0;i<20;i++){ float a=a0+float(i)*2.4,r=sqrt((float(i)+.5)/20.)*min(90.*f/z,.05); vec2 u=uv+vec2(cos(a),sin(a))*r*vec2(px.x/px.y,1.); vec4 H=texture(g,u); if(H.w<=0.) continue; vec3 Q=normalize(ray(u))*H.w-P; float l=length(Q); ao+=max(dot(Q/max(l,1.),G.xyz)-.12,0.)*smoothstep(220.,60.,l); } col*=1.-clamp(ao/20.*2.6,0.,.75);
  float e=0.; for(int i=0;i<4;i++){ vec2 u=uv+vec2(i==0?1:i==1?-1:0,i==2?1:i==3?-1:0)*px*1.5; vec4 H=texture(g,u); e=max(e,max(smoothstep(.35,.7,1.-dot(H.xyz,G.xyz)),smoothstep(.02,.05,abs(H.w-z)/z))*step(.001,H.w)); } col*=1.-.32*e*smoothstep(9000.,1500.,z); }
 if(plan==0) col=(col*(2.51*col+.03))/(col*(2.43*col+.59)+.14); o=vec4(pow(clamp(col,0.,1.),vec3(1./2.2)),1); }'''


def look(e, t, up=(0, 0, 1)):
    f = np.asarray(t, float) - e; f /= np.linalg.norm(f); up = np.array((0, 1, 0) if abs(f[2]) > .999 else up, float); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); M = np.eye(4); M[:3, :3] = [r, u, -f]; M[:3, 3] = -M[:3, :3] @ np.asarray(e, float); return M


def camera(R, spec):
    """-> (eye, target, CS2 FOV, file name part)"""
    L = R.L; c = L.boundary.mean(0); w, h = np.ptp(L.boundary, 0); s = max(w, h * 1.3); z = L.datum; q = spec.strip().lower().replace('eye at ', 'eye:').replace(' ', ''); a = q.split(':'); n = lambda t: [float(v) for v in t.split(',')]; safe = re.sub(r'[^a-z0-9]+', '_', q.replace('-', 'm')).strip('_')
    side = {'oblique': (-.38, -.86), 'south': (0, -.95), 'north': (0, .95), 'east': (1.0, 0), 'west': (-1.0, 0), 'plan': (0, -.02)}
    if a[0] in side: d = side[a[0]]; return np.array([c[0] + d[0] * s * .82, c[1] + d[1] * s * .82, z + s * (.55 if a[0] != 'plan' else 1.05)]), np.array([*(c + (0, -.03 * s * (a[0] != 'plan'))), z]), 60, a[0]
    if a[0] == 'gunship':
        o = L.orbit; t = math.radians(float(a[1])) if len(a) > 1 else 0.0; aim = n(a[3]) if len(a) > 3 else o['c']; return np.array([o['c'][0] + o['r'] * math.cos(t), o['c'][1] + o['r'] * math.sin(t), z + o['h']]), np.array([*aim[:2], float(R.height(*aim[:2])) + 40]), float(a[2]) if len(a) > 2 else 90, safe
    if a[0] == 'eye':
        x, y = n(a[1])[:2]; yw = math.radians(float(a[2])) if len(a) > 2 else math.atan2(c[1] - y, c[0] - x); e = np.array([x, y, float(R.height(x, y)) + C.EYE]); return e, e + (math.cos(yw), math.sin(yw), -.02), float(a[3]) if len(a) > 3 else 90, safe
    if a[0] == 'cam': return np.array(n(a[1])), np.array(n(a[2])), float(a[3]) if len(a) > 3 else 60, safe
    raise ValueError('unknown camera %r (see --help)' % spec)


class View:
    """GPU buffers of one layout; shot() renders one camera"""

    def __init__(self, R):
        import moderngl
        self.gl = moderngl; self.R = R; c = self.c = C.gl()
        if c is None: raise RuntimeError('no OpenGL: 3D views need the GPU')
        self.prog = c.program(vertex_shader=VS, fragment_shader=FS); self.post = c.program(vertex_shader='#version 330\nout vec2 uv; void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); uv=p; gl_Position=vec4(p*2.-1.,0,1); }', fragment_shader=POST); self.dep = c.program(vertex_shader='#version 330\nin vec3 p; uniform mat4 mvp; void main(){ gl_Position=mvp*vec4(p,1); }', fragment_shader='#version 330\nvoid main(){}')
        self.obj = [self._vao(scene(R)), None]; self.ter = [self._terrain(), self._outer()]; self.wat = self._water(); t = ground(R, min(8192, int(R.nx * R.cell / 1.6)), 1, True).im.transpose(1); self.alb = c.texture(t.size, 3, t.tobytes(), alignment=1); self.alb.build_mipmaps(); self.alb.anisotropy = 16; self.sun = np.array((-.52, -.55, .66)); self.sun /= np.linalg.norm(self.sun); self._shadow()

    def _vao(self, d, idx=None):
        if not len(d): return None
        b = self.c.buffer(np.asarray(d, 'f4').tobytes()); i = self.c.buffer(idx.astype('u4').tobytes()) if idx is not None else None; return self.c.vertex_array(self.prog, [(b, '3f 3f 3f', 'p', 'n', 'c')], i), self.c.vertex_array(self.dep, [(b, '3f 24x', 'p')], i)

    def _grid(self, xs, ys, z, hole=None):
        gy, gx = np.gradient(z, ys, xs); X, Y = np.meshgrid(xs, ys); n = np.stack([-gx, -gy, np.ones_like(z)], -1); n /= np.linalg.norm(n, axis=-1)[..., None]; d = np.concatenate([np.stack([X, Y, z], -1), n, np.ones_like(n)], -1).reshape(-1, 9); i = np.arange(z.size).reshape(z.shape); a, b, c, e = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]; T = np.stack([a, b, c, a, c, e], -1)
        if hole is not None: T = T[~hole]
        return self._vao(d, T.reshape(-1))

    def _terrain(self): R = self.R; return self._grid(R.xs[::2], R.ys[::2], np.where(R.rubble, R.sheet, R.ground)[::2, ::2])

    def _outer(self):
        """ground beyond the raster, in steps that grow until the fog hides it; invented, for looks only"""
        R = self.R; k = 16; z = R.ground[::k, ::k]; st = k * R.cell; n = 46; off = np.cumsum(st * 1.085 ** np.arange(n)); ax = lambda v: np.r_[v[0] - off[::-1], v[::k], v[::k][-1] + off]; xs, ys = ax(R.xs), ax(R.ys)
        e = np.pad(z, n, mode='edge').astype(float); X, Y = np.meshgrid(xs, ys); d = np.hypot(np.maximum(0, np.maximum(R.xs[0] - X, X - xs[-n - 1])), np.maximum(0, np.maximum(R.ys[0] - Y, Y - ys[-n - 1]))); t = np.clip(d / 4000, 0, 1); t = t * t * (3 - 2 * t)
        far = R.L.datum + 160 * np.sin(X / 2300.0 + 1) * np.cos(Y / 1900.0) + np.minimum(d * .035, 700); e = e * (1 - t) + far * t; hole = np.zeros((len(ys) - 1, len(xs) - 1), bool); hole[n:-n, n:-n] = True; return self._grid(xs, ys, e, hole)

    def _water(self):
        R = self.R; k = 2; w = (R.water > R.ground)[::k, ::k]
        if not w.any(): return None
        from scipy import ndimage as ndi
        w = ndi.binary_dilation(w); W = ndi.maximum_filter(R.water, 9)[::k, ::k]; j, i = np.nonzero(w); x, y, z = R.xs[::k][i], R.ys[::k][j], W[j, i] - .5; s = k * R.cell; q = lambda a, b: np.stack([x + a * s, y + b * s, z], -1); T = np.stack([q(-.5, -.5), q(.5, -.5), q(.5, .5), q(-.5, -.5), q(.5, .5), q(-.5, .5)], 1).reshape(-1, 3); return self._vao(np.concatenate([T, np.broadcast_to((0, 0, 1.), T.shape), np.broadcast_to(np.array(COL['water']) / 255, T.shape)], -1))

    def _shadow(self):
        c = self.c; R = self.R; ctr = np.array([*R.L.boundary.mean(0), R.L.datum]); r = float(np.hypot(*np.ptp(R.L.boundary, 0)) / 2) + 500; V = look(ctr + self.sun * 9000, ctr); O = np.diag([1 / r, 1 / r, -1 / 9000, 1.0]); O[2, 3] = -1; self.lm = O @ V; t = c.depth_texture((6144, 6144)); t.compare_func = '<='; t.repeat_x = t.repeat_y = False; f = c.framebuffer(depth_attachment=t); f.use(); f.clear(); c.enable(self.gl.DEPTH_TEST); c.disable(self.gl.CULL_FACE); self.dep['mvp'].write(self.lm.T.astype('f4').tobytes())
        for v in [self.obj[0]] + self.ter: v and v[1].render()
        self.sm = t

    planned = False

    def shot(self, spec, out, size=(1920, 1080), ss=2):
        c = self.c; R = self.R; e, t, fov, name = camera(R, spec); W, H = size[0] * ss, size[1] * ss; tv = .75 * math.tan(math.radians(fov) / 2); th = tv * W / H; low = name.startswith('eye'); nr, fr = (4.0 if low else 60.0), 60000.0; V = look(e, t); Pm = np.array([[1 / th, 0, 0, 0], [0, 1 / tv, 0, 0], [0, 0, -(fr + nr) / (fr - nr), -2 * fr * nr / (fr - nr)], [0, 0, -1, 0]])
        air = e[2] > R.L.datum + 3600
        if air and self.obj[1] is None: self.obj[1] = self._vao(scene(R, True))
        a, g = c.texture((W, H), 4, dtype='f2'), c.texture((W, H), 4, dtype='f4'); fb = c.framebuffer([a, g], c.depth_renderbuffer((W, H))); fb.use(); fb.clear(0, 0, 0, 0); c.enable(self.gl.DEPTH_TEST); p = self.prog; fog = (.72, .76, .80)
        for k, v in dict(sun=tuple(self.sun), eye=tuple(e), fogc=fog, ext=(R.x0, R.y0, R.nx * R.cell, R.ny * R.cell), fogd=(15000.0 if low else 34000.0), alb=0, sm=1).items(): p[k] = v
        li = R.L.d.get('light'); hx = lambda s: tuple(int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)); p['plan'] = self.post['plan'] = int(bool(li and self.planned)); hp = next((o for o in R.L['landmarks'] if o.get('shape') == 'cone'), None)
        if li and self.planned and hp:                       # the planned light: overcast, fog of the light key, heap with its own haze before the dark cloud bank
            fog = hx(li['fog_colour']); p['fogc'] = fog
            for u, w in (('fa', 'gradient_fog'), ('fb', 'cubemap_fog')): f_ = li[w]; p[u] = (float(f_['start']), float(f_['end']), float(f_['max']), float(f_['exp']))
            p['heap'] = (float(hp['at'][0]), float(hp['at'][1]), float(hp['r']), 0.0); p['hlit'] = hx(li['heap']['lit']); p['hshade'] = hx(li['heap']['shade']); p['hhaze'] = float(li['heap']['haze']); self.post['bank'] = hx(li['heap']['sky_behind']); self.post['top'] = hx(li['sky']['colour']); u = np.array(hp['at'], float) - e[:2]; self.post['bdir'] = tuple(u / np.hypot(*u))
        p['mvp'].write((Pm @ V).T.astype('f4').tobytes()); p['lm'].write(self.lm.T.astype('f4').tobytes()); self.alb.use(0); self.sm.use(1); p['mode'] = 1; [v and v[0].render() for v in self.ter]; p['mode'] = 0; o = self.obj[1 if air else 0]; o and o[0].render(); p['mode'] = 2; self.wat and self.wat[0].render()
        r = c.texture((W, H), 3); f2 = c.framebuffer([r]); f2.use(); c.disable(self.gl.DEPTH_TEST); a.use(0); g.use(1); q = self.post; q['c'] = 0; q['g'] = 1; q['px'] = (1 / W, 1 / H); q['f'] = .5 / tv; q['tn'] = (th, tv); q['fogc'] = fog; q['cam'].write(V[:3, :3].astype('f4').tobytes()); c.vertex_array(q, []).render(self.gl.TRIANGLES, 3); im = Image.frombytes('RGB', (W, H), r.read(alignment=1)).transpose(1).resize(size, 1)
        for x in (a, g, r, fb, f2): x.release()
        d = ImageDraw.Draw(im); x, y, z = (int(v) for v in e); s = '%s   |   %s, camera %d, %d, %d, FOV %d   |   grey box from the JSON' % (R.L.name, spec, x, y, z, fov); d.text((14, size[1] - 28), s, font=font(16), fill=(255, 255, 255), stroke_width=2, stroke_fill=(30, 30, 30)); im.save(out); return out


def load_eval(path, R, run=True):
    """(result, fields) of the evaluation, run now when missing or stale"""
    b = os.path.splitext(path)[0] + '.eval'; import layout_eval as E; src = [path, E.__file__, C.__file__]
    if not (os.path.exists(b + '.json') and os.path.exists(b + '.npz') and min(os.path.getmtime(b + '.json'), os.path.getmtime(b + '.npz')) > max(os.path.getmtime(p) for p in src)):
        if not run: return None, None
        E.main([path, '--quiet'])
    with open(b + '.json', encoding='utf8') as h: res = json.load(h)
    z = np.load(b + '.npz', allow_pickle=False); f = {k: z[k] for k in z.files if not k.startswith('path_')}; f['paths'] = [dict(a=k.split('_')[1], b=k.split('_', 2)[2], p=z[k]) for k in z.files if k.startswith('path_')]; return res, f


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('layout'); a.add_argument('--out'); a.add_argument('--top', action='store_true'); a.add_argument('--planned', action='store_true', help='light, fog and sky of the light key instead of the plain sun'); a.add_argument('--heat', default=''); a.add_argument('--cam', action='append', default=[]); a.add_argument('--size', default='1920x1080'); a.add_argument('--px', type=int, default=2400); a.add_argument('--no-eval', action='store_true'); o = a.parse_args(argv)
    if not (o.top or o.heat or o.cam): o.top = True; o.cam = ['oblique', 'gunship']
    path = os.path.abspath(o.layout); b = os.path.join(o.out or os.path.dirname(path), os.path.splitext(os.path.basename(path))[0]); heats = [h for h in o.heat.split(',') if h]; bad = [h for h in heats if h not in HEAT]
    if bad: a.error('unknown --heat %s (one of %s)' % (', '.join(bad), ', '.join(HEAT)))
    R = C.Raster(C.Layout(path)); res = f = None
    if o.top or heats:
        if not o.no_eval: res, f = load_eval(path, R)
        if o.top: print(top(R, b + '.top.png', res, f, None, o.px))
        for h in heats:
            if f is None: a.error('--heat needs the evaluation')
            print(top(R, b + '.top_%s.png' % h, res, f, h, o.px))
    if o.cam:
        v = View(R)
        v.planned = o.planned
        for c in o.cam: print(v.shot(c, b + '.%s.png' % camera(R, c)[3], tuple(int(x) for x in o.size.split('x'))))


if __name__ == '__main__':
    from runslots import wait_slot
    wait_slot()
    main()
