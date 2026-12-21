"""Builds trainface_test: an in-game test of which faces of a moving func_tracktrain catch players in CS2, and whether a train
carries a player standing on it. Decides whether scripted movers can keep a real solid train with only its leading face scripted
(docs/porting/scripted-movers.md). With --js, tools/trainpush.py is run on the map (it adds the point_script and writes the trains'
table into that copy of tools/trainpush.js); without it the map is the plain-engine test.

  python tools/tests/make_trainface_test.py <Valve addon_template map .vmap> <out .vmap> [--js <addon>/scripts/trainpush.js] [--inset]
  (--js: copy tools/trainpush.js there first; the map's point_script runs scripts/trainpush.vjs)

Starts from Valve's addon template map (spawns, sky, light); every test sits in its south strip (y -976..-480):
  1. wall      : a plain solid train, 32 x 192 x 48 u, back and forth along x at 80 u/s (OnPass !activator Reverse at both ends).
                 Low enough to jump on. Check each face: leading, trailing, sides, top.
  2. core_plat : 128 x 128 x 40 u, solid, back and forth along x at 80 u/s. Ride the top; stand in front of it.
                 --inset builds the first version: drawn mesh without collision, a toolsplayerclip core inset 16 u from both x ends.
  4. autostart : a small block with Initial Speed 80 and Reverse only on its far path_track: does Initial Speed work at all?
  1 and 2 start by input: logic_auto StartForward (warmup only: trains reset at round start) and a button (E) by the south strip.
  3. ledge1-3  : solid ledges 96 x 64 x 16 u, sliding 64 u out of a block in the south wall (+y) and back, tops at 48 / 96 / 144,
                 a 192 u platform behind them. Out: pause 2.5 s; in: pause 1 s; speeds 32 / 40 / 48 so they drift apart.
                 Climb out on them; stand under or beside one as it comes out.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dmx, vmapedit as V, watervol

DEV = b'materials/dev/reflectivity_50.vmat'
DEV2 = b'materials/dev/reflectivity_70.vmat'
STATIC = b'materials/dev/reflectivity_30.vmat'
CLIP = b'materials/tools/toolsplayerclip.vmat'


def build(src, out, js=None):
    m = V.Map(src)
    tm = V.Map(watervol.TEMPLATE)
    tnode = tm.children(tm.world)[0]

    def box(mn, mx, parent=None, mat=DEV, solid=True):
        j = watervol.box(m, tm, tnode, mn, mx, mat)
        if not solid: dmx.set_(m.E[j], b'physicsType', dmx.T_STR, b'none')
        dmx.geta(m.E[parent if parent is not None else m.world], b'children')[2].append(j)
        return j

    def train(name, origin, first, maxspeed, speed=0):
        return m.new_entity('func_tracktrain', origin, {
            'targetname': name, 'target': first, 'startspeed': str(maxspeed), 'speed': str(speed), 'spawnflags': '18',
            'velocitytype': '0', 'orientationtype': '0', 'height': '0', 'wheels': '50', 'bank': '0', 'dmg': '0',
            'MoveSound': '', 'MoveSoundPitch': '100'})

    def path(name, pos, nxt=None):
        return m.new_entity('path_track', pos, dict({'targetname': name}, **({'target': nxt} if nxt else {})))

    def label(text, pos):   # flat on the floor, like the template's own labels
        m.new_entity('point_worldtext', [pos[0], pos[1], 8], {'message': text, 'enabled': '1', 'fullbright': '1', 'color': '255 200 0 255',
                                                              'font_size': '40', 'font_name': 'Arial Black', 'world_units_per_pixel': '0.25',
                                                              'justify_horizontal': '1', 'justify_vertical': '0', 'depth_render_offset': '0.125'})

    y0 = -720.0
    # 1. plain solid wall, low enough to jump on
    w = train('wall', [-120, y0, 0], 'wall_a', 80, 80)
    box([-136, y0 - 96, 0], [-104, y0 + 96, 48], w)
    for n, x, nx in (('wall_a', -120, 'wall_b'), ('wall_b', 200, None)):
        p = path(n, [x, y0, 0], nx); m.add_conn(p, 'OnPass', '!activator', 'Reverse')
    label('1 SOLID TRAIN: leading / trailing / side faces, top', [40, y0 + 140, 72])

    # 2. a solid platform (default). --inset: the first version, a drawn mesh without collision + a toolsplayerclip core inset 16 u
    #    from both moving faces; the inset traps players without the script and lets them stand in the gap with it (21 Dec)
    c = train('core_plat', [400, y0, 0], 'core_a', 80, 80)
    if '--inset' in sys.argv:
        box([336, y0 - 64, 0], [464, y0 + 64, 40], c, DEV2, solid=False)
        box([352, y0 - 64, 0], [448, y0 + 64, 40], c, CLIP)
    else:
        box([336, y0 - 64, 0], [464, y0 + 64, 40], c, DEV2)
    for n, x, nx in (('core_a', 400, 'core_b'), ('core_b', 700, None)):
        p = path(n, [x, y0, 0], nx); m.add_conn(p, 'OnPass', '!activator', 'Reverse')
    label('2 PLATFORM: ride the top, stand in front', [550, y0 + 140, 72])

    # 3. ledges sliding out of the south wall
    box([830, -976, 0], [1250, -912, 192], mat=STATIC)            # housing; the ledges retract into it
    box([830, -976, 192], [1250, -880, 200], mat=STATIC)          # lip on top to stand on after climbing
    for k, (x, top, sp) in enumerate(((890, 48, 32), (1010, 96, 40), (1130, 144, 48)), 1):
        n = 'ledge%d' % k
        L = train(n, [x, -944, top - 16], n + '_in', sp)
        box([x - 48, -976, top - 16], [x + 48, -912, top], L)
        a = path(n + '_in', [x, -944, top - 16], n + '_out'); b = path(n + '_out', [x, -880, top - 16])
        m.add_conn(b, 'OnPass', '!activator', 'Stop'); m.add_conn(b, 'OnPass', '!activator', 'StartBackward', '', 2.5)
        m.add_conn(a, 'OnPass', '!activator', 'Stop'); m.add_conn(a, 'OnPass', '!activator', 'StartForward', '', 1.0)
    auto = m.new_entity('logic_auto', [1040, -800, 16], {'spawnflags': '0'})
    for k in (1, 2, 3): m.add_conn(auto, 'OnMapSpawn', 'ledge%d' % k, 'StartForward', '', 10.0 + 0.7 * k)
    # both started by input too: in game (21 Dec) neither moved from its Initial Speed with OnPass Reverse on its start node
    for n in ('wall', 'core_plat'): m.add_conn(auto, 'OnMapSpawn', n, 'StartForward', '', 10.0)
    # 4. diagnostic: Initial Speed 80 and NO Reverse on its start node. Moves at spawn = the start node's OnPass Reverse fired at spawn
    #    and stopped 1 and 2 (dead end behind the start); stays put = CS2 ignores Initial Speed
    d = train('autostart', [-120, -540, 0], 'auto_a', 80, 80)
    box([-136, -556, 0], [-104, -524, 32], d, DEV2)
    path('auto_a', [-120, -540, 0], 'auto_b'); pb = path('auto_b', [200, -540, 0]); m.add_conn(pb, 'OnPass', '!activator', 'Reverse')
    label('4 MOVES AT SPAWN? (initial speed, no Reverse on start)', [40, -500, 72])
    # trains are reset at round start (the logic_auto start only lasts the warmup, 21 Dec): a button (+use) starts 1, 2 and 4 again
    box([392, -592, 0], [440, -560, 40], mat=STATIC)               # stand
    btn = m.new_entity('func_button', [416, -576, 56], {'targetname': 'start_btn', 'spawnflags': '1025', 'wait': '1', 'speed': '5',
                                                       'lip': '0', 'movedir': '0 0 0', 'sounds': '0', 'locked_sound': '0'})
    box([400, -584, 40], [432, -568, 72], btn, DEV2)
    for n in ('wall', 'core_plat', 'autostart'): m.add_conn(btn, 'OnPressed', n, 'StartBackward')   # they park at the far end
    label('START BUTTON (E): starts 1, 2 and 4', [416, -620, 72])
    # the push script, by the real tool (tools/trainpush.py + tools/trainpush.js); without --js the map is the plain-engine test
    if js:
        import types, trainpush as TP
        c = types.SimpleNamespace(log=[])
        table = TP.run(m, c, 'wall,core_plat,autostart,ledge*', 'push_script', 'scripts/trainpush.vjs')
        print('\n'.join(c.log))
        if not table: raise SystemExit('trainpush failed')
        TP.write_js(js, table)
    label('3 LEDGES: climb out, stand under / beside', [1040, -760, 72])
    m.save(out)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--js'); ap.add_argument('--inset', action='store_true')
    a = ap.parse_args()
    args = [a.src, a.out]
    build(a.src, a.out, a.js)
    print('wrote', args[1])
