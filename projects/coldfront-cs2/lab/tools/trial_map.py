"""trial_map.py: the switch for our own tank in the tank trial. Collects its files, checks them, writes the compile list and the map mg_tanklab_own.

  python lab/tools/trial_map.py [--tank w|e] [--from <folder in addon form>]
  ... --check                            is the staged tank still the builder's newest? Compares every file, changes nothing (exit 1: stage it again)
  ... --no-fx                            without our own muzzle blast and trail: the script then plays the stock flash
  ... --off                              takes our own tank out of the staged trial again (the grey stand-in needs nothing of this)

mg_tanklab_own = the same yard as mg_tanklab with cf_tank_w1_* in it (hull, turret, barrel, roof gun, both tracks, wreck, camera, dust, smoke and fire, all sounds). mg_tanklab stays
as it is, and tools/try_tank.py starts mg_tanklab_own only when its .vpk and all seven compiled models are there and newer than their sources; else the stand-in.
Without --from: the newest complete build of the tank among the builders' folders. Everything goes to lab/out/trial/addon; nothing into CS2.
Never compiled: whether resourcecompiler takes the models is not known here. AI-generated (Claude) for skink52."""
import argparse, glob, json, os, re, shutil, subprocess, sys, time
sys.dont_write_bytecode = True
LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); ROOT = os.path.dirname(LAB)
OUT = LAB + '/out/trial/addon'; MAP = 'mg_tanklab_own'; T = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/models/tanks'
PARTS = ('hull', 'turret', 'barrel', 'roof_mg', 'track_l', 'track_r'); HOME = (-1536, -32, 0)
FROM = {'w': [T + '/out/cf_tank_w', T + '/w1/cf_tank_w', T + '/w1/out/cf_tank_w'], 'e': [T + '/out/cf_tank_e', T + '/e1/out/cf_tank_e', T + '/e1/cf_tank_e']}
FX = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/fx/final'; BURN = FX[:-5] + 'burn'; PD = 'particles/coldfront/'; SHOT = ('cf_tank_shot_w', 'cf_tank_shot_e', 'cf_tank_shot_dust', 'cf_tank_shot_dust_pave', 'cf_shell_trail')      # written by fx/final/tank_fx.py
OURS = ('models/', 'materials/', 'particles/', 'soundevents/')
KEEP = ('.vmdl', '.vmat', '.smd', '.dmx', '.fbx', '.png', '.tga', '.exr')
vmdl = lambda s, q: 'models/coldfront/cf_tank_%s/cf_tank_%s_%s.vmdl' % (s, s, q)


def whole(d, s): return all(os.path.isfile('%s/%s' % (d, vmdl(s, q))) for q in PARTS + ('wreck',))


def tank_entities(s, P):
    """as tools/gen/play.py machines() puts them on the real map; the camera has spawnflags 2, as the one proven in this yard"""
    x, y, z = HOME; n = 'cf_tank_w1_'; dyn = lambda q, at, **k: dict(cls='prop_dynamic_override', name=n + q, origin=list(at), angles=[0, 0, 0], keys=dict(model=vmdl(s, q), **k))
    hull = dict(solid='6', model_archetype='', spawnflags='2560', LagCompensate='0', NoInterpolate='0', CreateNavObstacle='0', fademindist='-1', fademaxdist='0', health='100000', interactExclude='player')
    E = [dyn('hull', HOME, **hull)] + [dyn(q, [a + b for a, b in zip(HOME, P['parts'][q]['pivot_hull'])], solid='0') for q in PARTS[1:]] + [dyn('wreck', (3808, 2800, -185), solid='6')]
    fx = lambda name, like, at, own: dict(next(e for e in own if e['name'] == like), name=name, origin=list(at))
    return E, fx


def newest_build(a, s):
    """the folder of the builder with the newest complete tank, or an empty string"""
    have = [a.src] if a.src else [d for d in FROM[s] if whole(d, s)]; have = [d for d in have if whole(d, s)]
    return max(have, key=lambda d: os.path.getmtime('%s/%s' % (d, vmdl(s, 'hull')))) if have else ''


def wanted(src):
    for d, _, F in os.walk(src):
        for f in F:
            q = os.path.relpath(os.path.join(d, f), src).replace(os.sep, '/')
            if f.lower().endswith(KEEP) and q.startswith(('models/', 'materials/')): yield q


def effects(root):
    """{name: text} of our particles in an addon-shaped folder, or {} when one of the five the entities name is missing"""
    d = '%s/%s' % (root, PD); F = {os.path.basename(f): open(f, 'rb').read() for f in glob.glob(d + '*.vpcf')}; return F if all(n + '.vpcf' in F for n in SHOT) else {}


def shot_entities(fx, own, shells):
    """the names of fx/CONTRACT: a shot for each tank, dust and paving dust 1-2 West and 3-4 East, a trail on every shell prop (shell_<n> in this yard, the trail has the real map's name). They wait beside the shells in the pen; the script moves them"""
    def part(name, effect, at, **k): e = fx(name, 'fx_boom_1', at, own); e['keys'] = dict(e['keys'], effect_name='%s%s.vpcf' % (PD, effect), start_active='0', **k); return e
    E = [part('cf_fx_shot_%s_%d' % (s, i), 'cf_tank_shot_' + s, (3700, 2700, 32)) for s in 'we' for i in (1, 2)] + [part('cf_fx_%s_%d' % (n, i), k, (3700, 2700, 8)) for n, k in (('shotdust', 'cf_tank_shot_dust'), ('shotpave', 'cf_tank_shot_dust_pave')) for i in range(1, 5)]
    return E + [part('cf_' + e['name'] + '_trail', 'cf_shell_trail', e['origin'], parentname=e['name']) for e in shells]


def burn_entities(fx, own):
    """what a hit tank shows (models/tanks/burn_fx.py), by the names of the real map"""
    E = []
    for q in ('thin', 'dark', 'burn', 'death'): e = fx('cf_tank_w1_' + q, 'fx_boom_1', (3700, 2700, 32), own); e['keys'] = dict(e['keys'], effect_name='%scf_tank_%s.vpcf' % (PD, q), start_active='0'); E.append(e)
    return E


def sound_entities(fx, own):
    """the script's own sounds, as tools/gen/play.py pools() puts them on the real map. The yard had none of them until 24 Dec 2026: every cf.* sound was silent there (skink52's second drive)"""
    tab = {m[1]: int(m[2]) for m in re.finditer(r'(\w+): \{ pool: (\d+), gap: [\d.]+, r: (\d+)', open(ROOT + '/src/09_cfg_sound.js', encoding='utf8').read())}; E = []; need = set()
    def one(name, ev): e = fx(name, 'snd_idle_D1', (3700, 2700, 32), own); e['keys'] = dict(targetname=name, soundName=ev, startOnSpawn='0', toLocalPlayer='0', stopOnNew='0', saveAndRestore='0'); need.add(ev); return e
    for ev, n in tab.items(): E += [one('cf_snd_' + ev, 'cf.%s.flat' % ev)] + [one('cf_snd3d_%s_%d' % (ev, i), 'cf.' + ev) for i in range(1, n + 1)]
    E.append(one('cf_tank_w1_fire', 'cf.tank_burn')); f = LAB + '/out/trial/sound_need.json'; json.dump(sorted(need), open(f, 'w', encoding='utf8'))
    if subprocess.call([sys.executable, '-B', ROOT + '/tools/cf_sounds.py', '--need', f, '--out', OUT + '/soundevents/soundevents_addon.vsndevts']): sys.exit('stopped: the sound events could not be written')
    return E


def check(a, s):
    """the stage against the builder's newest folder, file by file"""
    try: J = json.load(open(LAB + '/out/trial/own_tank.json', encoding='utf8'))
    except (OSError, ValueError): print('no tank is staged: run trial_map.py --tank %s' % s); return 1
    s = J['tank']; src = newest_build(a, s)
    if not src: print('the builder has no complete tank now; the staged one stays (from %s)' % J['source']); return 0
    A, B = set(wanted(src)), set(wanted(OUT)); same = lambda q: os.path.getsize(src + '/' + q) == os.path.getsize(OUT + '/' + q) and open(src + '/' + q, 'rb').read() == open(OUT + '/' + q, 'rb').read()
    diff = sorted((A ^ B) | {q for q in A & B if not same(q)}); at = lambda d, Q: time.strftime('%d %b %H:%M', time.localtime(max(os.path.getmtime(d + '/' + q) for q in Q)))
    print('builder %s: %s, last file %s. Stage: made %s' % (s, src, at(src, A), at(OUT, B) if B else 'never'))
    if time.time() - max(os.path.getmtime(src + '/' + q) for q in A) < 600: print('NOTE: a file of it is younger than 10 minutes: is the builder finished?')
    A1, B1 = effects(FX), effects(OUT)
    if J.get('effects') and any(B1.get(f) != t for f, t in A1.items()): diff.append('the muzzle blast (%s)' % PD)
    print('OK: the stage is the newest tank' if not diff else 'OLD: %d files differ, first %s. Run: python trial_map.py --tank %s' % (len(diff), ', '.join(diff[:3]), s)); return int(bool(diff))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--tank', choices='we', default='w'); ap.add_argument('--from', dest='src', default=''); ap.add_argument('--off', action='store_true'); ap.add_argument('--no-fx', dest='no_fx', action='store_true'); ap.add_argument('--check', action='store_true'); a = ap.parse_args(); s = a.tank
    if a.check: return check(a, s)
    src = newest_build(a, s); n = mb = 0; newest = 0
    if not src and not a.off: print('no complete tank model: all seven parts are needed. Looked in: ' + ', '.join([a.src] if a.src else FROM[s])); return 1
    lst = LAB + '/out/trial/own_compile_list.txt'
    for d in ('models', 'materials', 'particles', 'soundevents'): shutil.rmtree(OUT + '/' + d, ignore_errors=True)       # our own staging folder
    for f in (lst, '%s/maps/%s.vmap' % (OUT, MAP), LAB + '/out/trial/own_tank.json'):      # without own_tank.json the launcher takes the stand-in
        if os.path.exists(f): os.remove(f)
    if a.off: print('our own tank is out of the staged trial'); return 0
    for d, _, F in os.walk(src):
        for f in F:
            q = os.path.relpath(os.path.join(d, f), src).replace('\\', '/')
            if not f.lower().endswith(KEEP) or not q.startswith(('models/', 'materials/')): continue
            t = '%s/%s' % (OUT, q); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copyfile(os.path.join(d, f), t); n += 1; mb += os.path.getsize(t) / 1e6; newest = max(newest, os.path.getmtime(os.path.join(d, f)))      # the copy gets today's time: newer than any compile of an older stage
    print('tank %s from %s: %d files, %.0f MB, newest %s' % (s, src, n, mb, time.strftime('%d %b %H:%M', time.localtime(newest))))
    if time.time() - newest < 600: print('NOTE: a file of it is younger than 10 minutes: is the builder finished?')
    shot = {} if a.no_fx else effects(FX)
    for f, t in shot.items(): os.makedirs(OUT + '/' + PD, exist_ok=True); open(OUT + '/' + PD + f, 'wb').write(t)
    burn = sorted(glob.glob(BURN + '/' + PD + '*.vpcf'))
    for f in burn: os.makedirs(OUT + '/' + PD, exist_ok=True); shutil.copyfile(f, OUT + '/' + PD + os.path.basename(f))
    print('smoke, fire and explosion: %d particle files from %s' % (len(burn), BURN))
    print('muzzle blast: %d particle files from %s' % (len(shot), FX) if shot else 'muzzle blast: the stock flash (%s)' % ('--no-fx' if a.no_fx else 'nothing complete in ' + FX))
    sys.path.insert(0, ROOT + '/tools'); import own_addon as O                               # read only: its checks and its order
    C = O.Check(OUT); C.have = {q for q in C.have if q.startswith(OURS)}; C.run(); L = [q for q in O.compile_list(OUT) if q.startswith(OURS)]; snd = 'soundevents/soundevents_addon.vsndevts'
    A = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/content/csgo_addons/mg_tanklab/'; open(lst, 'w', encoding='utf8', newline='\n').write('\n'.join(A + q for q in L) + '\n')
    for t in sorted(set(C.bad))[:20]: print('BAD  ' + t)
    print('compile list: %s, %d materials, %d models and %d particles' % (lst, *(sum(q.endswith(x) for q in L) for x in ('.vmat', '.vmdl', '.vpcf'))))
    # the map: make_map.py as it is, with more entities handed to it. The sound events come out of it as well
    P = O.parts('tanks')['cf_tank_' + s]; sys.path.insert(0, LAB + '/map'); import make_map as M; base = M.load
    E, fx = tank_entities(s, P); own = base('entities.json'); E += [fx('cf_tank_w1_cam', 'tk_D1_cam', (HOME[0] - 60, HOME[1], 170), own), fx('cf_tank_w1_dust', 'fx_dust_1', (HOME[0] - 140, HOME[1], 4), own)]
    mz = fx('cf_fx_muzzle_1', 'fx_boom_1', (3700, 2700, 32), own); mz['keys'] = dict(mz['keys'], effect_name='particles/weapons/cs_weapon_fx/weapon_muzzle_flash_huntingrifle.vpcf'); E.append(mz)      # the real map's (tools/gen/ctx.py)
    for q, like in (('snd', 'snd_idle_D1'), ('snd2', 'snd_drive_D1')): E.append(fx('cf_tank_w1_' + q, like, (HOME[0], HOME[1], 60), own))
    E += sound_entities(fx, own) + (burn_entities(fx, own) if burn else [])
    if shot: E += shot_entities(fx, own, [e for e in own if re.fullmatch(r'shell_\d+', e['name'] or '')])
    for e in E: e['keys'] = dict({k: ('cf_tank_w1_hull' if v == 'tk_D1_hull' else v) for k, v in e['keys'].items()}, targetname=e['name'])
    M.load = lambda name: own + E if name == 'entities.json' else base(name); out = '%s/maps/%s.vmap' % (OUT, MAP); M.build(out); ok = M.verify(out)
    if snd not in L and os.path.exists(OUT + '/' + snd): open(lst, 'a', encoding='utf8', newline='\n').write(A + snd + '\n')
    json.dump(dict(tank=s, source=src, files=n, models=[vmdl(s, q) for q in PARTS + ('wreck',)], effects=[PD + f for f in sorted(shot)], errors=sorted(set(C.bad))), open(LAB + '/out/trial/own_tank.json', 'w', encoding='utf8'), indent=1)
    return 0 if ok and not C.bad else 1


if __name__ == '__main__': sys.exit(main())
