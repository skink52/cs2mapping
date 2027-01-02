"""lab.py: the test map mg_cfr2_rider: eight bikes ridden by the clips, a script that swings the bar and rides them round. Writes only that addon.
  python lab.py make          <work>/lab/addon (content) and lot.txt       python lab.py build [--map-only]   copies it and compiles (through D:/work/warfare4/turn.py)       AI-generated (Claude) for skink52."""
import json, os, re, shutil, subprocess, sys, uuid
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); P = os.path.abspath(H + '/../../../..').replace('\\', '/'); R = 'C:/source1/cs2mapping'; sys.path[:0] = [P + '/tools', R + '/create', R + '/tools']
import lab_map as LM
NAME = 'mg_cfr2_rider'; W = os.environ.get('RIDER_WORK', 'F:/CS2Offload/coldfront_r2_20270101/rider'); O = W + '/lab'; CS = LM.CS2; CON, GAME = ['%s/%s/csgo_addons/%s' % (CS, k, NAME) for k in ('content', 'game')]
STAGE = os.environ.get('RIDER_UNIFORMS', 'D:/work/warfare3/stage/own_addon'); RIG = os.environ.get('CF_WORK', 'D:/work/warfare3') + '/models/bikes/rider/addon'; BIKES = 'D:/work/warfare3/models/bikes/out/addon'; UNI = ['cf_west_rifle_1', 'cf_west_gunner', 'cfwnbc', 'cf_east_rifle_1', 'cfearmour', 'cfwsnow']
PM = json.load(open(H + '/../../parts.json'))['models']; REF = LM.REF
# name, side, uniform of driver, of passenger, way: a = bar on the carrier's attachment, s = bar moved by the script, p = arm props (way A; needs the props of parts.py in the addon)
AG, AT = 'agents/models/ctm_swat/ctm_swat_varianth.vmdl', 'agents/models/tm_phoenix/tm_phoenix.vmdl'      # CS2's own skeleton: the body for a model the table does not know
BIKE = [('b1', 'w', 'cf_west_gunner', 'cf_west_rifle_1', 's'), ('b2', 'w', 'cfwnbc', 'cf_west_gunner', 's'), ('b3', 'w', 'cfwsnow', 'cfwnbc', 's'), ('b4', 'e', 'cfearmour', 'cf_east_rifle_1', 's'),
        ('c1', 'w', 'cf_west_rifle_1', 'cfwsnow', 's'), ('c2', 'w', AG, AG, 's'), ('c3', 'e', 'cf_east_rifle_1', 'cfearmour', 's'), ('c4', 'e', AT, AT, 's')]      # every body our uniforms have, in both seats of every machine it rides (2 Jan)


def make():
    shutil.rmtree(O + '/addon', ignore_errors=True); os.makedirs(O + '/addon/maps/scripts', exist_ok=True); A = O + '/addon'
    for s in (RIG, BIKES): shutil.copytree(s, A, dirs_exist_ok=True)
    todo = ['models/player/gmod/%s/%s.vmdl' % (u, u) for u in UNI]; seen = set()
    while todo:
        q = todo.pop(); s = STAGE + '/' + q
        if q in seen or not os.path.exists(s): continue
        seen.add(q); os.makedirs(os.path.dirname(A + '/' + q), exist_ok=True); shutil.copy2(s, A + '/' + q)
        if q.endswith(('.vmdl', '.vmat')): todo += REF.findall(open(s, encoding='utf8', errors='replace').read())
        if q.endswith('.dmx'): todo += sorted({m.decode().replace('\\', '/').lower() for m in re.findall(rb'materials[\\/][\w\\/.\-]+?\.vmat', open(s, 'rb').read())})
    LM.NAME = NAME; LM.GROUP = 'cfr2'; L = LM.Lab(O); G, PR, vm = LM.G, LM.PR, LM.vmaplib; x0, y0, x1, y1 = -1400, -1400, 1400, 1400
    L.block((x0, y0, -32), (x1, y1, 0), LM.CEIL, 'ground')
    for k, (p, q) in enumerate((((x0, y0, 0), (x1, y0 + 16, 60)), ((x0, y1 - 16, 0), (x1, y1, 60)), ((x0, y0 + 16, 0), (x0 + 16, y1 - 16, 60)), ((x1 - 16, y0 + 16, 0), (x1, y1 - 16, 60)))): L.block(p, q, LM.PLASTER, 'edge%d' % k)
    G.shell((-1700, -1700, -600, 1700, 1700, 1300), LM.SKY, group=LM.GROUP, key='sky')
    base = dict(solid='0', skin='default', disableshadows='0', rendercolor='255 255 255'); anim = lambda a: dict(StartingAnim=a, IdleAnim=a, StartingAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', use_animgraph='0')
    hang = lambda p, at: dict(parentname=p, parentAttachmentName=at, useLocalOffset='1', local__origin='0 0 0', local__angles='0 0 0', local__scales='1 1 1'); K = dict(json.load(open(W + '/ride_clips.json'))['body'], **{AG: 'S', AT: 'S'}); path = lambda u: u if u.endswith('.vmdl') else 'models/player/gmod/%s/%s.vmdl' % (u, u)
    info = []; parts = json.load(open(W + '/rider_parts.json'))
    for i, (n, s, d, p, way) in enumerate(BIKE):
        o = ((i % 4) * 170 - 255, -300 if i < 4 else 300, 1); m = PM['cf_bike_' + s]; q = m['models']; put = lambda k, model, **kv: L.ent('prop_dynamic', o, (0, 0, 0), n + '_' + k, model=model, **{**base, **kv})
        put('body', q['body']); put('wf', q['wheel']); put('wr', q['wheel']); rig = 'models/coldfront/rider/cfr_ride_{0}{1}/cfr_ride_{0}{1}.vmdl'.format(s, '_f0' if way == 'f' else '')
        if way == 'p':
            put('fork', q['fork'])
            for g, mo in parts[s]['models'].items(): put(g, mo)
        else:
            put('rigd', rig, **anim('d%s_s20_l06' % K[d])); put('rigp', rig, **anim('p%s_l06' % K[p])); put('figd', path(d), use_animgraph='0', **hang(n + '_rigd', '!bonemerge')); put('figp', path(p), use_animgraph='0', **hang(n + '_rigp', '!bonemerge'))
            put('fork', q['fork'], **(hang(n + '_rigd', 'bar') if way == 'a' else {}))
        info.append(dict(n=n, s=s, way=way, at=o, kd=K.get(d, ''), kp=K.get(p, ''), hub_f=m['hub_front'], hub_r=m['hub_rear'], r=m['wheel_radius'], arms=parts[s]))
    for k, u in enumerate(UNI): L.ent('prop_dynamic', (900, -300 + 60 * k, 1), (0, 180, 0), 'stand_%d' % k, model='models/player/gmod/%s/%s.vmdl' % (u, u), **base)
    L.ent('light_environment', (0, 0, 1000), (38, 205, 0), 'lab_sun', copy=True, color='255 236 214', brightness='0.9', castshadows='1', directlight='1', skycolor='196 212 235', skyintensity='0.7', angulardiameter='2.0')
    L.ent('env_sky', (64, 0, 1000), name='sky', copy=True, skyname='materials/skybox/sky_overcast_01.vmat', tint_color='255 255 255', brightnessscale='1.0')
    g = lambda i: '%g %g %g' % ((x0, y0, -220) if i == 0 else (x1, y1, 220)); L.ent('env_combined_light_probe_volume', (0, 0, 200), key='probe', copy=True, box_mins=g(0), box_maxs=g(1), voxel_size='96.0', indoor_outdoor_level=0, flood_fill='1', bakefarz='4096', edge_fade_dists='0 32 0')
    vm.set_key(G.lmres_box((x0, y0, -8, x1, y1, 200), LM.GROUP), 'lmres', LM.GROUP); G.nav_seed((-24, -24, 2, 24, 24, 34), LM.GROUP, key='nav')
    for k in range(8): L.ent('info_player_terrorist' if k % 2 else 'info_player_counterterrorist', (-700, -200 + 50 * k, 8), (0, 0, 0), key='start', enabled='1', priority='0')
    L.ent('info_map_parameters', (0, 0, 500), name='map_params', buying='0', usenormalspawnsfordm='1', disableautogenerateddmspawns='1'); L.ent('point_script', (0, 0, 520), name='lab', cs_script='maps/scripts/%s.vjs' % NAME)
    arms = re.sub(r'(?s)\nif \(typeof process.*', '\n', open(H + '/../arms.mjs', encoding='utf8').read()).replace('export ', ''); s = open(H + '/lab_script.js', encoding='utf8').read().replace('/*ARMS*/', arms).replace('/*BIKES*/null', json.dumps(info)); open(A + '/maps/scripts/%s.js' % NAME, 'w', newline='\n', encoding='utf8').write(s)
    def settle(d):
        fixed = {id(e) for e in vm.keys_used.values()} | L.old
        for i, e in enumerate(vm.walk(d.root, set())):
            if id(e) not in fixed: e.guid = uuid.uuid5(vm.NODE_NS, '%s/#%d' % (LM.GROUP, i)).bytes
    G.finish(L.d, A + '/maps/%s.vmap' % NAME, group=LM.GROUP, keep=lambda c: c.type not in ('CMapEntity', 'CMapMesh', 'CMapGroup'), extra_refs=(G.NAVATTR, G.LMRES, LM.SKY, LM.CLIP), entities_json=O + '/entities.json', before_save=settle)
    Q = [os.path.relpath(os.path.join(d, f), A).replace('\\', '/') for d, _, F in os.walk(A) for f in F if f.endswith(('.vmat', '.vmdl', '.js'))]; Q.sort(key=lambda q: ({'t': 0, 'l': 1, 's': 2}[q[-1]], q)); open(O + '/lot.txt', 'w', newline='\n').write('\n'.join(Q) + '\n'); print(len(Q), 'files to compile;', len(seen), 'of the uniforms')


def build():  # python D:/work/warfare4/turn.py rider -- python lab.py build
    # runs inside turn.py: only this addon is written
    os.makedirs(CON, exist_ok=True); shutil.copytree(O + '/addon', CON, dirs_exist_ok=True); RC = [sys.executable, R + '/tools/rcompile.py']; new = []
    for q in open(O + '/lot.txt').read().split():
        c = '%s/%s_c' % (GAME, re.sub(r'\.js$', '.vjs', q))
        if '--map-only' in sys.argv: new += [q] if q.endswith('.js') else []
        else: new.append(q)
    p = O + '/lot_abs.txt'; open(p, 'w', newline='\n').write('\n'.join('%s/%s' % (CON, q) for q in new) + '\n'); r = subprocess.call(RC + ['asset', '--list', p, '--log', O + '/rc_lot.log'], cwd=W); print('assets exit', r, flush=True)
    lost = [q for q in new if not os.path.exists('%s/%s_c' % (GAME, re.sub(r'\.js$', '.vjs', q)))]; print('not there:', lost[:12], flush=True)
    if '--no-map' not in sys.argv: r = subprocess.call(RC + ['map', '%s/maps/%s.vmap' % (CON, NAME), '--preset', os.environ.get('PRESET', 'full'), '--novis', '--log', O + '/rc_map.log'], cwd=W); print('map exit', r, os.path.exists('%s/maps/%s.vpk' % (GAME, NAME)), flush=True)
    if not os.path.exists(CON + '/addoninfo.txt') and os.path.exists(CS + '/content/csgo_addons/addon_template/addoninfo.txt'): shutil.copy2(CS + '/content/csgo_addons/addon_template/addoninfo.txt', CON)


if __name__ == '__main__': dict(make=make, build=build)[sys.argv[1]]()
