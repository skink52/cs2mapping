"""Pictures of many houses: python street.py ten | town [--draft]. AI-generated (Claude) for skink52."""
import os, sys, math, json, time
from assemble import house, FACADES
from check import check


def ten(side='west', seed=7):
    """ten narrow-fronted houses in a row, wall 0 to the street; types, colours and signs from the same chooser the town uses"""
    from house import key_rng
    from town import choose, MIX, ROOFS, PAINTS, PAINTS_EAST
    r = key_rng(seed, side); x = 0.0; out = []; done = []
    for i in range(10):
        W = float(r.choice([190, 210, 230, 250, 280])); D = float(r.choice([250, 280, 320])); e = float(r.choice([280, 300, 340, 360, 390, 420])); gb = r.rand() < .6 and W < 260; gap = 4.0 if r.rand() < .7 else 60.0; f2 = [400, 4 if gap < 12 else gap, 200, out[-1]['gap'] if out else 300]
        q = choose((x + W / 2, 0), done, side, list(MIX[side]), (seed, side, i), MIX[side]); done.append(q); shop = q['sign'] >= 0 and i % 3 != 1; q['sign'] = q['sign'] if shop else -1; lit = i in (3, 7)
        h = house((W, D), e, 'flat' if q['facade'] == 'sixties' else 'gable', seed=q['seed'], side=side, ridge=(W if gb else D) * float(r.uniform(.42, .55)), ridge_axis='y' if gb else 'x', facade=q['facade'], tint=q['tint'], front=0, free=f2, shop_front=shop, lit=lit, sign=max(q['sign'], 0), roof_tint=ROOFS[side][q['roof']], paint=(PAINTS_EAST if side == 'east' else PAINTS)[q['paint']])
        out.append(dict(h=h, x=x + W / 2, y=D / 2 + (r.rand() * 10 if i else 0), gap=gap, size=(W, D), eave=e, key=(q['facade'], q['tint']), sign=q['sign'])); x += W + gap
    return out


if __name__ == '__main__':
    import scene; dr = '--draft' in sys.argv; out = os.environ.get('SHOTS', 'renders'); lod = int(os.environ.get('LOD', 0)); scene.reset(); scene.ground(20000)
    if sys.argv[1] in ('ten', 'ten_east'):
        side = 'east' if 'east' in sys.argv[1] else 'west'; T = ten(side); scene.sun(20 + 180, 38, 1.6); N = 0
        for i, t in enumerate(T):
            h = t['h']; e = check(h, t['size'], t['eave'], h['info']['ridge']); print(i, t['size'], t['eave'], h['info']['facade'], 'body', h['body'].tris() + h['extra'].tris(), 'trim', [m.tris() for m in h['trim']], 'eco', h['info']['eco'], e or 'ok'); N += h['body'].tris() + h['trim'][lod].tris()
            for k in ('body', 'extra', 'glass'): scene.add('%d%s' % (i, k), h[k], (t['x'], t['y'], 0))
            scene.add('%dt' % i, h['trim'][lod], (t['x'], t['y'], 0))
        w = T[-1]['x']; res = (1920, 640) if not dr else (1500, 500)
        scene.shot(out + '/street_%s.jpg' % side, (w / 2, -1500, 180), (w / 2, 0, 230), 86, res, 16 if dr else 48); scene.shot(out + '/street_%s_eye.jpg' % side, (-60, -330, 64), (w * .45, 40, 210), 74, (1100, 720) if dr else (1600, 1000), 16 if dr else 48)
    if sys.argv[1] == 'ruins':
        from ruin import KINDS
        scene.sun(200, 38, 1.6)
        for j, f in enumerate(('timber', 'render')):
            for i, k in enumerate(KINDS):
                h = house((250, 300), 360, 'gable', seed=20 + i, side='west', ridge=140, facade=f, tint=i, front=0, free=(300, 60, 200, 60), state='ruin', ruin_kind=k); print(k, f, h['body'].tris() + h['extra'].tris(), [m.tris() for m in h['trim']], check(h, (250, 300), 360, 140) or 'ok')
                for q, m in (('b', h['body']), ('e', h['extra']), ('t', h['trim'][lod])): scene.add('%d%d%s' % (i, j, q), m, (i * 400, j * 600, 0))
        res = (1200, 720) if dr else (1800, 1080); n = 10 if dr else 48; only = [v for v in sys.argv[2:] if v[0] != '-']
        for v, e, t, f in (('ruins', (150, -900, 560), (560, 150, 110), 72), ('ruins_eye', (690, -230, 64), (830, 160, 110), 80), ('ruins_back', (1240, 1500, 560), (500, 350, 120), 68), ('ruins_street', (250, -420, 64), (440, 60, 110), 76)):
            if not only or v in only: scene.shot('%s/%s.jpg' % (out, v), e, t, f, res, n)
    if sys.argv[1] == 'damaged':
        scene.sun(200, 38, 1.6)
        for i, (f, d, pw) in enumerate((('timber', 0.0, (0, 60, 96)), ('timber', .8, None), ('render', .9, None), ('east', .6, (0, 190, 96)))):
            S = (250, 290); h = house(S, 350, 'gable', seed=60 + i, side='east' if i == 3 else 'west', ridge=140, facade=f, tint=i, front=0, free=(400, 60, 200, 60), damage=d, passage=pw, dormers=[], ridge_axis='x'); print(f, d, h['body'].tris(), [m.tris() for m in h['trim']], check(h, S, 350, 140) or 'ok')
            for k, m in (('b', h['body']), ('e', h['extra']), ('g', h['glass']), ('t', h['trim'][lod])): scene.add('%d%s' % (i, k), m, (i * 330, 0, 0))
        scene.shot(out + '/damaged.jpg', (495, -1150, 420), (495, 0, 240), 62, (1500, 640) if dr else (1900, 800), 16 if dr else 48)
