"""make_addon.py: the test addon zz_hudflood (one room, one HUD entity, flood.js). AI-generated (Claude) for skink52, 27 Dec 2026.
  python make_addon.py build      writes it to work/addon beside this file (SF_HOME), nothing in CS2's folders
  python make_addon.py install    copies it to content/csgo_addons/zz_hudflood (a folder of its own) and compiles it: script, layout, styles, map without light (about a minute). Refuses while CS2 or a compiler runs
  python make_addon.py remove     deletes the two zz_hudflood folders again (only if they are ours: marker file)"""
import os, shutil, subprocess, sys
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); H = os.environ.get('SF_HOME') or HERE + '/work'; A = 'zz_hudflood'; REPO = os.path.abspath(HERE + '/../../..').replace('\\', '/'); CS2 = os.environ.get('SF_GAME') or 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive'
sys.path[:0] = [REPO + '/create', REPO + '/tools']; OUT = H + '/addon'; C, G = '%s/content/csgo_addons/%s' % (CS2, A), '%s/game/csgo_addons/%s' % (CS2, A); MARK = 'HUDFLOOD_TEST.txt'
def build():
    import vmapgen as V, vmaplib
    shutil.rmtree(OUT, ignore_errors=True)
    for d in ('maps/scripts', 'panorama/layout/custom_game', 'panorama/styles/custom_game'): os.makedirs('%s/%s' % (OUT, d))
    shutil.copy2(HERE + '/flood.js', OUT + '/maps/scripts/flood.js'); open('%s/%s' % (OUT, MARK), 'w').write('test addon of create/test/hudflood, may be deleted\n')
    # what a picture of the client shows: a head line, 20 x 20 labels (a text begins with its size and number: "60-012"), 8 x 64 squares that are green while any class is on them. All on black.
    row = lambda c, L: '<Panel class="%s" hittest="false">\n%s</Panel>\n' % (c, ''.join(L))
    ids = row('Head', ['<Label class="H" hittest="false" text="hudflood" />\n'])
    for r in range(20): ids += row('Row', ['<Label id="t%d" class="T" hittest="false" text="{s:v}" />\n' % (r * 20 + i) for i in range(20)])
    for r in range(8): ids += row('Sq', ['<Panel id="p%d" class="F" hittest="false" />\n' % (r * 64 + i) for i in range(64)])
    open(OUT + '/panorama/layout/custom_game/hudflood.xml', 'w', newline='\n').write('<root>\n<styles>\n<include src="file://{resources}/styles/custom_game/hudflood.css" />\n</styles>\n<Panel class="Root" hittest="false">\n<Panel id="Wrap" class="Wrap" hittest="false">\n' + ids + '</Panel>\n</Panel>\n</root>\n')
    css = ['.Root { width: 100%; height: 100%; }', '.Wrap.hid { visibility: collapse; }', '.Wrap { width: 100%; height: 100%; flow-children: down; background-color: #000000; }', '.Head { width: 100%; height: 4%; flow-children: right; }', '.H { font-size: 26px; color: #ff40ff; margin-left: 40%; }',
           '.Row { width: 100%; height: 4%; flow-children: right; }', '.T { width: 5%; height: 100%; overflow: clip; text-overflow: clip; white-space: nowrap; font-size: 22px; color: #ffffff; }',
           '.Sq { width: 100%; height: 2%; flow-children: right; }', '.F { width: 1.5625%; height: 100%; background-color: #202020; }'] + ['.F.c%d { background-color: #00ff00; }' % i for i in range(200)]
    open(OUT + '/panorama/styles/custom_game/hudflood.css', 'w', newline='\n').write('\n'.join(css) + '\n')
    # "many": 32 more layout entities. Of each the client shows one cell of a 20 x 2 grid (m0 ... m31): green with its text on it once it has both; what fills the entity is in labels nobody sees
    ids = row('Off', ['<Label id="t%d" hittest="false" text="{s:v}" />\n' % i for i in range(400)]) + ''.join(row('Row', ['<Label id="m%d" class="M" hittest="false" text="{s:v}" />\n' % (r * 20 + i) for i in range(20)]) for r in range(2))
    open(OUT + '/panorama/layout/custom_game/hudmany.xml', 'w', newline='\n').write('<root>\n<styles>\n<include src="file://{resources}/styles/custom_game/hudmany.css" />\n</styles>\n<Panel class="Many" hittest="false">\n' + ids + '</Panel>\n</root>\n')
    open(OUT + '/panorama/styles/custom_game/hudmany.css', 'w', newline='\n').write('.Many { width: 100%; height: 100%; flow-children: down; }\n.Off { visibility: collapse; }\n.Row { width: 100%; height: 4%; flow-children: right; }\n.M { width: 5%; height: 100%; overflow: clip; white-space: nowrap; font-size: 22px; color: #000000; }\n.M.on { background-color: #00ff00; }\n')
    # a map of ours as the template (its root and world settings); everything in it is left out
    d = V.open_map('%s/content/csgo_addons/mg_freedm/maps/mg_hellmatch.vmap' % CS2, OUT); w = V.world_of(d); k = w.attr('children'); k[2] = []
    V.room((-512, -512, 0, 512, 512, 256), 'materials/dev/reflectivity_50.vmat')
    for i in range(8):
        V.ent('info_player_terrorist', (-300 + 80 * i, -300, 8), (0, 90, 0), enabled='1', priority='0'); V.ent('info_player_counterterrorist', (-300 + 80 * i, 300, 8), (0, 270, 0), enabled='1', priority='0')
    V.ent('point_script', (0, 0, 64), targetname='flood_script', cs_script='maps/scripts/flood.vjs')
    V.ent('custom_hud_layout', (32, 0, 64), targetname='flood_hud', layout='panorama/layout/custom_game/hudflood.vxml', observable='0')
    for i in range(1, 33): V.ent('custom_hud_layout', (32, 8 * i, 64), targetname='flood_many%d' % i, layout='panorama/layout/custom_game/hudmany.vxml', observable='0')
    k[2] = list(vmaplib.new_children); names = sorted(vmaplib.counts); pre = {a[0]: a for a in d.prefix[0]}
    pre['map_asset_references'][2] = list(vmaplib.materials_used); pre['map_subasset_reference_types'][2] = ['entity'] * len(names); pre['map_subasset_reference_names'][2] = names; pre['map_subasset_reference_counts'][2] = [vmaplib.counts[n] for n in names]
    d.elements = [d.root]; d.save('%s/maps/%s.vmap' % (OUT, A)); print('built', OUT, dict(vmaplib.counts))
def busy():
    t = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True).stdout.lower(); L = [n for n in ('cs2.exe', 'resourcecompiler.exe', 'vrad3.exe') if '"%s"' % n in t]
    if os.path.exists('D:/work/GPU_RESERVED.txt'): L.append('GPU_RESERVED.txt')
    if L: print('NOT NOW:', ', '.join(L)); sys.exit(3)
def ours():
    for p in (C, G):
        if os.path.isdir(p) and p == C and not os.path.exists('%s/%s' % (p, MARK)): print('there is another', p); sys.exit(4)
def install():
    busy(); ours(); build(); shutil.rmtree(C, ignore_errors=True); shutil.copytree(OUT, C); import rcompile as R; L = H + '/compile_%s.log'
    r = R.compile_assets([C.replace('/', os.sep) + os.sep + p.replace('/', os.sep) for p in ('maps/scripts/flood.js', 'panorama/styles/custom_game/hudflood.css', 'panorama/layout/custom_game/hudflood.xml', 'panorama/styles/custom_game/hudmany.css', 'panorama/layout/custom_game/hudmany.xml')], force=True, log=L % 'assets'); print('assets', r['ok'], r.get('errors', [])[:4])
    if not r['ok']: return 1
    r = R.build_map(('%s/maps/%s.vmap' % (C, A)).replace('/', os.sep), preset='fast', log=L % 'map', timeout=900); print('map', r['ok'], '%.0f s' % r['seconds'], r.get('errors', [])[:4]); return 0 if r['ok'] else 1
def remove():
    busy(); ours()
    for p in (C, G): shutil.rmtree(p, ignore_errors=True); print('gone' if not os.path.exists(p) else 'STILL THERE', p)
if __name__ == '__main__':
    a = sys.argv[1:] or ['']
    if a[0] not in ('build', 'install', 'remove'): print(__doc__); sys.exit(2)
    sys.exit(globals()[a[0]]() or 0)
