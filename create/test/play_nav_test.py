"""Test of check_play.py's nav model (Adapter.nav_model) and of its check 1c (Adapter.from_above) on rooms made of boxes. Synthetic, no CS2, no map file.

usage: python create/test/play_nav_test.py        about 10 s; exit code 1 when a check fails
How far checked: Unit tested. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import contextlib, io, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import check_play as CP
BAD = []


def check(name, ok, more=''):
    print('%-4s %s %s' % ('ok' if ok else 'FAIL', name, more))
    if not ok: BAD.append(name)


def scene(boxes, spawns, navboxes=()):
    """boxes: [(lo, hi, kind)]"""
    T = [CP.box_tris(np.array(a, float), np.array(b, float)) for a, b, k in boxes]; W = CP.K_WORLD
    ents = [dict(i=i, cls='info_target', name='spawn_%d' % i, model='', o=tuple(map(float, p)), a=(0., 0., 0.), s=(1., 1., 1.), solid='', msg='', vg='', nav='', parent='') for i, p in enumerate(spawns)]
    return dict(ents=ents, tris=np.concatenate(T), kinds=np.concatenate([np.full(len(t), b[2], np.int8) for t, b in zip(T, boxes)]), srcs=np.concatenate([np.full(len(t), -1 - i) for i, t in enumerate(T)]),
                meshes=[dict(kind=b[2], mat='m', mats=['m'], lo=list(b[0]), hi=list(b[1]), vg='', parent='', pname='') for b in boxes], props=[], trunks=[], ladders=[], navboxes=list(navboxes), stock=[], stock_measured=[])


class Map(CP.Adapter):
    extent = (0.0, 0.0, 1024.0, 512.0); nav_model = True; from_above = True
    def worlds(self, ctx): return {'a': ctx.points(r'spawn_\d+')}


def run(sc, only, **kw):
    A = Map()
    for k, v in kw.items(): setattr(A, k, v)
    keep = CP.load_scene; CP.load_scene = lambda *a, **k: sc; out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out): ctx = CP.run('synthetic', A, only=set(only.split(',')))
    finally: CP.load_scene = keep
    return ctx, out.getvalue()


W, CLIP = CP.K_WORLD, CP.K_CLIP
SPAWN = [(128, 256, 8)]
FLOOR2 = [((0, 0, -64), (504, 512, 0), W), ((512, 0, -64), (1024, 512, 0), W)]


def slots():
    """two floors with 8 u of nothing between them, 40 u deep: a player strides over it, the nav stops"""
    ctx, t = run(scene(FLOOR2 + [((504, 0, -64), (512, 512, -40), W)], SPAWN), '1,9'); r = ctx.res
    check('slot: one, along the whole edge', len(r['9']['slots']) == 1 and r['9']['slots'][0][0] >= 60, str(r['9']['slots']))
    check('slot: the check fails, the player\'s own walk does not', 'nav' in ctx.fails and 'walkability' not in ctx.fails and r['1']['walkable_cells'] > 1900, '%s, %d cells' % (ctx.fails, r['1']['walkable_cells']))
    ctx, t = run(scene(FLOOR2 + [((504, 0, -64), (512, 512, 0), W)], SPAWN), '9'); check('slot closed: clean', not ctx.res['9']['slots'] and not ctx.fails, str(ctx.fails))
    ctx, t = run(scene(FLOOR2 + [((504, 0, -64), (512, 512, -40), W)], SPAWN), '9', nav_model=False); check('off by default: nothing reported', 'slots' not in ctx.res['9'] and not ctx.fails)


def clips():
    """a wall with a window (sill 40 u), a player clip in it, and a yard 80 u lower behind: bots climb in and never leave"""
    wall = [((500, 0, -200), (524, 192, 200), W), ((500, 320, -200), (524, 512, 200), W), ((500, 192, -200), (524, 320, 40), W)]
    yard = [((0, 0, -200), (500, 512, 0), W), ((524, 0, -200), (1024, 512, -80), W)]; clip = [((508, 192, 40), (516, 320, 200), CLIP)]
    ctx, t = run(scene(yard + wall + clip, SPAWN), '1,9'); r = ctx.res['9']
    check('clip: bots drop into the yard and stay', len(r['nav_traps']) == 1 and r['nav_traps'][0][0] > 500, str(r['nav_traps']))
    check('clip: a player does not get in', ctx.res['1']['walkable_cells'] < 1200, str(ctx.res['1']['walkable_cells']))
    ctx, t = run(scene(yard + wall + clip, SPAWN, [('NONAV', 'win', [500, 192, 0, 524, 320, 120])]), '9'); check('clip with a NONAV box in the window: no trap', not ctx.res['9']['nav_traps'], str(ctx.res['9']['nav_traps']))
    level = [((0, 0, -64), (1024, 512, 0), W), ((500, 0, 0), (524, 192, 200), W), ((500, 320, 0), (524, 512, 200), W), ((508, 192, 0), (516, 320, 200), CLIP)]
    ctx, t = run(scene(level, SPAWN), '9'); check('a doorway shut by a clip alone is counted once', len(ctx.res['9']['clip_ways']) == 1 and not ctx.res['9']['nav_traps'], str(ctx.res['9']['clip_ways']))


def above():
    """a walled court open to the sky: only somebody from above gets in, and he stays"""
    court = [((0, 0, -64), (1024, 512, 0), W), ((600, 100, 0), (900, 116, 200), W), ((600, 384, 0), (900, 400, 200), W), ((600, 100, 0), (616, 400, 200), W), ((884, 100, 0), (900, 400, 200), W)]
    ctx, t = run(scene(court, SPAWN), '1'); r = ctx.res['1c']
    check('court: found and failed', len(r['large']) == 1 and r['large'][0][0] > 150 and 'places from above' in ctx.fails, str(r['large']))
    ctx, t = run(scene(court, SPAWN), '1', inplay=lambda x, y, z: x < 550); check('court outside the play space: counted, not failed', not ctx.fails and ctx.res['1c']['cells_outside'] > 150, str(ctx.res['1c']))
    for h, stays in ((60, False), (72, True)):
        low = [b if b[0] != (884, 100, 0) else ((884, 100, 0), (900, 400, h), W) for b in court]; ctx, t = run(scene(low, SPAWN), '1')
        check('a wall of %d u: %s' % (h, 'he stays' if stays else 'a crouch jump gets him out'), bool(ctx.res['1c']['large']) == stays, str(ctx.res['1c']['large']))


if __name__ == '__main__':
    for f in (slots, clips, above): f()
    print('%d failed' % len(BAD)); sys.exit(1 if BAD else 0)
