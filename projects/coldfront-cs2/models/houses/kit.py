"""Single pieces for building by hand or for walls that belong to no house: wall bays, corners, gables, roof pieces. house() does not need them; both use the same parts,
so they match. python kit.py -> out/kit/*, renders/kit.jpg with --shot. AI-generated (Claude) for skink52."""
import os, sys, json
import numpy as np
from house import *
from house import Ctx, Frame
from assemble import cfg, wall_band, opening, plinth, string_course, slate_wall, gable_band, quoins, FACADES, WALL
from roof import Roof


def _ctx(facade, tint, seed, side, lod, **kw):
    H = cfg((128, 128), 280, 'gable', seed, side, facade, tint, (200,) * 4, dict(kw, red=kw.get('red', False))); H.update(wall=0, storey=0, damage=float(kw.get('damage', 0)), depth=(128, 128), posts=[]); H['fig_share'] = 1.0; H['mix'] = False; c = Ctx(lod); c.paint = H['paint']; return c, H


def wall_bay(facade='timber', width=128, height=136, kind='win', ground=False, tint=0, seed=1, side='west', lod=0, **kw):
    """an open wall panel: outer face on y = 0 looking to -y, x 0..width, z 0..height. kind: blind, win, win2, door, shop, passage"""
    c, H = _ctx(facade, tint, seed, side, lod, **kw); fr = Frame((0, 0), (width, 0)); m = width / 2; ops = []
    if kind == 'win': ops = [dict(kind='win', s0=m - 20, s1=m + 20, z0=44 if ground else 41, z1=98 if ground else 93)]
    if kind == 'win2': ops = [dict(kind='win', s0=m - 41.5, s1=m - 4.5, z0=41, z1=93), dict(kind='win', s0=m + 4.5, s1=m + 41.5, z0=41, z1=93)]
    if kind == 'door': ops = [dict(kind='door', s0=m - 32, s1=m + 32, z0=0.0, z1=104.0)] if width >= 96 else [dict(kind='door', s0=m - 23, s1=m + 23, z0=16.0, z1=116.0)]
    if kind == 'shop': ops = [dict(kind='shop', s0=m - 46, s1=m + 46, z0=30.0, z1=100.0)]
    if kind == 'passage': ops = [dict(kind='passage', s0=m - 48, s1=m + 48, z0=0.0, z1=112.0)]
    H['storey'] = 0 if ground else 1; tf = facade == 'timber' and not ground
    if facade == 'slate' and not ground: slate_wall(c, H, fr, 0, height, ops, 31.0)
    else: wall_band(c, fr, 0, width, 0, height, ops, H['strip'] if ground else H['strip_up'], seed * 37.0 % 400, H['tint'], not ground)
    for o in ops: opening(c, fr, o, H, not tf)
    if tf: timber_band(c, fr, width, 0, height, ops, H, corner=(False, False))
    if ground: plinth(c, H, fr, ops)
    elif facade != 'timber': string_course(c, H, fr, 0)
    return c.m


def corner(facade='timber', height=136, ground=False, tint=0, seed=1, side='west', lod=0, **kw):
    """an outer corner, 32 u of wall each way: along y = 0 (x 0..32) and x = 0 (y 0..32), outside at -x and -y"""
    c, H = _ctx(facade, tint, seed, side, lod, **kw); A, B = Frame((0, 0), (32, 0)), Frame((0, 32), (0, 0)); tf = facade == 'timber' and not ground
    for w, fr in ((0, A), (3, B)):
        H['wall'] = w; H['storey'] = 0 if ground else 1
        if facade == 'slate' and not ground: slate_wall(c, H, fr, 0, height, [], 31.0)
        else: wall_band(c, fr, 0, 32, 0, height, [], H['strip'] if ground else H['strip_up'], 50.0 * w, H['tint'], not ground)
        e = 0 if w == 0 else 1; K = dict(strip=H['timber'])
        if tf:
            s = 4.15 if e == 0 else 27.85; member(c, fr, [(s, 10), (s, height - 9)], 13.7, 2.7, side=(e == 0, e == 0) if e == 0 else (False, True), **K)
            for z, h in ((5, 10), (height - 4.5, 9)): member(c, fr, [(-2.7 if e == 0 else 0, z), (32 if e == 0 else 34.7, z)], h, 2.7, u0=z, **K)
        elif ground: plinth(c, H, fr, []); quoins(c, H, fr, height, [False, True, True, False], w, [])
        else: string_course(c, H, fr, 0)
    return c.m


def roof_piece(length=128, span=230, ridge=127, ends='none', strip='tile', tint=(1, 1, 1), seed=1, side='west', lod=0, facade='timber', dormer=False):
    """a length of roof along x, eave at z = 0 on y = +-span/2; ends: none (joins on), left, right, both (verge there). With a gable wall under each closed end"""
    c, H = _ctx(facade, 0, seed, side, lod); g = {'none': (0, 0), 'left': (1, 0), 'right': (0, 1), 'both': (1, 1)}[ends]; ov = [13.0, 9.0 * g[1], 13.0, 9.0 * g[0]]
    R = Roof((-length / 2, -span / 2, length / 2, span / 2), 0.0, ridge, 'x', 'gable', ov); R.sag = 0.0; R.damage = 0; R.body(c, strip, tint, 40.0); m = c.m
    if ends in ('none', 'left', 'right'):                      # the open end has no edge board
        keep = [i for i in range(len(m.P)) if not (m.tag[i] in ('eave', 'soffit') and ((np.ptp(m.P[i][:, 0]) < .01) and ((m.P[i][0, 0] < 0) != bool(g[0]) if m.P[i][0, 0] < 0 else not g[1])))]
        n = Mesh()
        for i in keep: n.add(m.P[i], m.UV[i], m.mat[i], m.layer[i], m.tint[i], m.sm[i], m.tag[i])
        c.m = n
    party = [False, not g[1], False, not g[0]]; R.trims(c, H, strip, tint, party, None)
    if dormer: R.dormer(c, H, -1, 0.0, strip, tint)
    for w, k in ((3, g[0]), (1, g[1])):
        if not k: continue
        C = [(-length / 2, -span / 2), (length / 2, -span / 2), (length / 2, span / 2), (-length / 2, span / 2)]; fr = Frame(C[w], C[(w + 1) % 4]); H['wall'], H['storey'] = w, 3; lim = R.lim(fr.W); st = H['strip_up'] if facade != 'slate' else 'slate'
        o = [dict(kind='win', s0=fr.W / 2 - 15, s1=fr.W / 2 + 15, z0=26, z1=66)] if R.under(15) > 75 else []; zz = [0, min(70.0, ridge - 6.0), ridge - 6.0] if ridge > 80 else [0, ridge - 6.0]
        for a, b in zip(zz[:-1], zz[1:]): gable_band(c, fr, a, b, lim, R, [q for q in o if q['z0'] < b and q['z1'] > a], st, 20.0, H['tint'])
        for q in o: opening(c, fr, q, H, facade != 'timber')
        if facade == 'timber': timber_band(c, fr, fr.W, 0, zz[1], o, dict(H, sill=28.0, head=66.0), top=True, gable=lim)
    return c.m


def lean_to(length=120, depth=80, high=110, low=78, facade='brick', strip='tile', tint=0, seed=1, side='west', lod=0):
    """a pent-roofed shed for the back of a house: its high side (y = +depth/2) stands against the wall. Closed shell; x along length"""
    c, H = _ctx(facade, tint, seed, side, lod); x0, x1, y0, y1 = -length / 2, length / 2, -depth / 2, depth / 2; C = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; st = H['strip']; k = (high - low) / depth; o = 7.0; t = 4.0; q = lambda P, us, vs, s=st, tn=H['tint'], tag='wall': c.strip(s, P, us, vs, 30.0, 'body', tn, tag=tag)
    ops = [dict(kind='door', s0=14.0, s1=58.0, z0=0.0, z1=min(low - 6, 72.0))]; H['wall'] = 0; f = Frame(C[0], C[1]); wall_band(c, f, 0, length, 0, low, ops, st, 30.0, H['tint']); w = ops[0]; reveal(c, f, w, 5.0, st, H['tint'], sides='lrt'); c.cell('garage', [f(w['s0'], 0, -5), f(w['s1'], 0, -5), f(w['s1'], w['z1'], -5), f(w['s0'], w['z1'], -5)], 'body', tint=(.52, .46, .40), fr=(0, 0, .5, 1), tag='pane')
    q([(x1, y0, 0), (x1, y1, 0), (x1, y1, high), (x1, y0, low)], [0, depth, depth, 0], [0, 0, high, low]); q([(x0, y1, 0), (x0, y0, 0), (x0, y0, low), (x0, y1, high)], [0, depth, depth, 0], [0, 0, low, high]); q([(x1, y1, 0), (x0, y1, 0), (x0, y1, high), (x1, y1, high)], [0, length, length, 0], [0, 0, high, high])
    X0, X1, Y0, zl = x0 - 5, x1 + 5, y0 - o, low - k * o; sl = np.hypot(depth + o, high - zl)
    for P, us, vs, s in (([(X0, Y0, zl + t), (X1, Y0, zl + t), (X1, y1, high + t), (X0, y1, high + t)], [X0, X1, X1, X0], [0, 0, sl, sl], strip), ([(X0, Y0, zl), (X1, Y0, zl), (X1, Y0, zl + t), (X0, Y0, zl + t)], [X0, X1, X1, X0], [2, 2, 6, 6], 'timber2'), ([(X1, Y0, zl), (X1, y1, high), (X1, y1, high + t), (X1, Y0, zl + t)], [0, sl, sl, 0], [2, 2, 6, 6], 'timber2'), ([(X0, y1, high), (X0, Y0, zl), (X0, Y0, zl + t), (X0, y1, high + t)], [0, sl, sl, 0], [2, 2, 6, 6], 'timber2'),
                         ([(X1, y1, high), (x1, y1, high), (x0, y1, high), (X0, y1, high), (X0, y1, high + t), (X1, y1, high + t)], [0, 5, length, length + 5, length + 5, 0], [2, 2, 2, 2, 6, 6], 'timber2'), ([(X0, Y0, zl), (x0, y0, low), (x1, y0, low), (X1, Y0, zl)], [X0, x0, x1, X1], [8, 0, 0, 8], 'boards'), ([(X0, Y0, zl), (X0, y1, high), (x0, y1, high), (x0, y0, low)], [0, sl, sl, 8], [0, 0, 5, 5], 'boards'), ([(X1, y1, high), (X1, Y0, zl), (x1, y0, low), (x1, y1, high)], [sl, 0, 8, sl], [0, 0, 5, 5], 'boards')): q(P, us, vs, s, (1, 1, 1), 'roof')
    plinth(c, H, f, ops)
    if lod < 2: c.box((X0, y1 - 3, high + t - 1.5), (X1 - X0, 0, 0), (0, 3, 0), (0, 0, 6), 'zinc', 'xXyYZ')
    return c.m


def yard_wall(length=256, high=88, gate=True, seed=1, side='west', lod=0, tint=0):
    """a plastered yard wall 12 u thick along x with a coping and a boarded gate; closed shell"""
    c, H = _ctx('render' if side == 'west' else 'east', tint, seed, side, lod); a, b = Frame((-length / 2, -6), (length / 2, -6)), Frame((length / 2, 6), (-length / 2, 6)); st = H['strip']; m = length / 2; g = [dict(kind='gate', s0=m - 44, s1=m + 44, z0=0.0, z1=high - 8)] if gate else []
    for f in (a, b): wall_band(c, f, 0, length, 0, high, g, st, 20.0, H['tint'])
    for f in (a, b):
        for o in g: reveal(c, f, o, 4.0, st, H['tint'], sides='lrt'); c.cell('garage', [f(o['s0'], 0, -4), f(o['s1'], 0, -4), f(o['s1'], o['z1'], -4), f(o['s0'], o['z1'], -4)], 'body', tint=(.42, .38, .33), tag='pane')
    for x, s in ((-length / 2, -1), (length / 2, 1)): P = [(x, -6 * s, 0), (x, 6 * s, 0), (x, 6 * s, high), (x, -6 * s, high)]; c.strip(st, P, [0, 12, 12, 0], [0, 0, high, high], 60.0, 'body', H['tint'], tag='wall')
    L = length / 2 + 1; e = 8.5
    for P, us, vs in (([(-L, -e, high), (L, -e, high), (L, -e, high + 3), (-L, -e, high + 3)], [0, 1, 1, 0], [0, 0, 3, 3]), ([(L, e, high), (-L, e, high), (-L, e, high + 3), (L, e, high + 3)], [0, 1, 1, 0], [0, 0, 3, 3]), ([(-L, -e, high + 3), (L, -e, high + 3), (L, 0, high + 7), (-L, 0, high + 7)], [0, 1, 1, 0], [3, 3, 12, 12]), ([(L, e, high + 3), (-L, e, high + 3), (-L, 0, high + 7), (L, 0, high + 7)], [0, 1, 1, 0], [3, 3, 12, 12])): c.strip('slate' if side == 'east' else 'ridge', P, [u * length for u in us], [min(v, 8) for v in vs])
    for s in (-1, 1): P = [(s * L, -s * e, high), (s * L, s * e, high), (s * L, s * e, high + 3), (s * L, 0, high + 7), (s * L, -s * e, high + 3)]; c.strip('slate' if side == 'east' else 'ridge', P, [0, 17, 17, 8.5, 0], [0, 0, 3, 7, 3])
    c.strip(st, [(-length / 2, -6, high), (length / 2, -6, high), (length / 2, 6, high), (-length / 2, 6, high)], [0, length, length, 0], [90, 90, 102, 102], 0, 'body', H['tint'], tag='roof'); return c.m


def pieces():
    """name -> function(lod)"""
    P = {}
    for f in FACADES:
        for w in (64, 128):
            for g in (0, 1):
                for k in ('blind', 'win') + (('door',) if g else ()) + (('shop', 'passage') if g and w == 128 else ()) + (('win2',) if not g and w == 128 else ()):
                    P['bay_%s_%d_%s_%s' % (f, w, 'g' if g else 'u', k)] = lambda lod, f=f, w=w, g=g, k=k: wall_bay(f, w, 136, k, bool(g), lod=lod, side='east' if f == 'east' else 'west', carve=False)
        for g in (0, 1): P['corner_%s_%s' % (f, 'g' if g else 'u')] = lambda lod, f=f, g=g: corner(f, 136, bool(g), lod=lod)
    for f in FACADES: P['gable_%s' % f] = lambda lod, f=f: roof_piece(64, 230, 127, 'left', facade=f, strip='slate' if f == 'slate' else 'tile', lod=lod)
    for s in ('tile', 'slate'):
        for l in (64, 128): P['roof_%s_%d' % (s, l)] = lambda lod, s=s, l=l: roof_piece(l, strip=s, lod=lod)
        P['roof_%s_128_dormer' % s] = lambda lod, s=s: roof_piece(128, strip=s, lod=lod, dormer=True)
    for f in ('brick', 'render', 'east'): P['lean_to_%s' % f] = lambda lod, f=f: lean_to(facade=f, lod=lod, side='east' if f == 'east' else 'west', strip='slate' if f == 'east' else 'tile')
    for sd in ('west', 'east'):
        for g in (0, 1): P['yard_wall_%s%s' % (sd, '_gate' if g else '')] = lambda lod, sd=sd, g=g: yard_wall(gate=bool(g), side=sd, lod=lod)
    return P


def export_kit(out, used):
    """every piece as its world-mesh JSON and its trim model; -> faults"""
    from export import world, write_model, REL; from check import coplanar, uv_ok, open_edges; from assemble import weld_t
    rel = REL + '/kit'; d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); R = {}; bad = 0
    for n, fn in pieces().items():
        M = [fn(l) for l in (0, 1, 2)]; tr = [m.select('trim') for m in M]; body = weld_t(M[0].select('body')); ex = M[0].select('extra'); solid = n[:4] in ('lean', 'yard'); oe = open_edges(body) if solid else []; z = [q for m in tr if m.P for q in coplanar([body, ex, m])]; u = uv_ok(body) + sum(uv_ok(m) for m in tr if m.P)
        if z or u or oe: bad += 1; print(n, 'coplanar', len(z), 'uv', u, 'open edges', len(oe))
        mdl = write_model(out, rel, n, tr, M[0].select('glass'), []); json.dump(dict(shell=[world(body, used)], extra=[world(ex, used)] if ex.P else [], trim=dict(model=mdl, bakelighting=0) if mdl else None), open(os.path.join(d, n + '.json'), 'w'), separators=(',', ':'), default=float); R[n] = dict(shell=body.tris() + ex.tris(), trim=[m.tris() for m in tr])
    json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kit_parts.json'), 'w'), indent=0); return len(R), bad


if __name__ == '__main__':
    import tex
    print('%d pieces, %d with faults' % export_kit(tex.OUT, {}))
    if '--shot' in sys.argv:
        import scene; scene.reset(); scene.ground(); scene.sun(200); P = pieces(); y = 0
        for j, f in enumerate(FACADES):
            x = -720.0; col = [q for q in P if q.startswith(('bay_%s_' % f, 'corner_%s_' % f))]
            for z0, g in ((0, 'g'), (150, 'u')):
                x = -760.0
                for q in [q for q in col if '_%s' % g in q.split(f)[1]]:
                    m = P[q](0); scene.add(q, m, (x, j * 420, z0)); x += (64 if '_64_' in q else 32 if 'corner' in q else 128) + 26
        for i, q in enumerate([q for q in P if q[:4] in ('gabl', 'roof', 'lean', 'yard')]): scene.add(q, P[q](0), (900 + (i % 3) * 330, (i // 3) * 520, 20))
        out = os.environ.get('SHOTS', 'renders'); scene.shot(out + '/kit.jpg', (250, -1500, 1500), (300, 900, 0), 58, (1500, 850), 20)
