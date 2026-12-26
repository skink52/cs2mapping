"""cf_guns.py: Coldfront's own guns in CS2's weapon classes: models, skins and their numbers in weapons.vdata. Compiles nothing, writes nothing into CS2.

  python models/guns/cf_guns.py               all steps          lab | in | vdata | check = one step          --only g3a3,mg3

lab    the clouds' .glb files -> CS2 weapon source (gun_build.py of the gun lab, used as it is) in <LAB>; about 20 s a gun
in     lab -> <OUT>/models/weapons/cf/<gun> and materials/..., the eject point and particles of our gun, the skins: material groups `camo` = 1 (arctic), `gold` = 2, `camo2` = 3 (autumn,
       as soon as every gun has its pictures). The server plugin counts on that order (`Skin` input). RPD and Mosin come from Monsoon's tree
vdata  the weapons.vdata of models/torch/build_torch.py with our classes changed key by key -> <OUT>/scripts/weapons.vdata, table -> <WORK>/own/guns/weapons.json
check  every file the models and materials name is there, groups, LODs, numbers: exit 1 on a fault
After the torch or the launchers were built again: `vdata` again (tools/own_addon.py says so). The switch in the script is src/09_cfg_own_guns.js.
Look, name and shot sound change, every number stays that of the class it was before (weapon_mp5sd: of weapon_famas). Valve's files and what is made from them stay out of git.
AI-generated (Claude) for skink52."""
import io, json, os, re, shutil, sys
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flash_fx
WORK = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3'); SRC = os.environ.get('CF_GUNS_SRC', 'D:/work/coldguns'); LAB = SRC + '/lab'; OUT = WORK + '/own/guns/out'; TORCH = WORK + '/repair/addon/scripts/weapons.vdata'
GUNLAB = 'D:/work/gunlab/tools'; MONSOON = 'D:/work/monsoon_g11/projects/monsoon-cs2/out/addon'; SKINS = [('camo', 'arctic'), ('gold', 'gold')]
RIFLE_CASE = ('particles/weapons/cs_weapon_fx/weapon_shell_casing_9mm.vpcf', 'particles/weapons/cs_weapon_fx/weapon_shell_casing_rifle.vpcf')
# gun: class, name; swap = particles of the class's model that do not fit ours (old, new, the new one's config: a config the particle does not know shows nothing at all, G3A3, 26 Dec); eject = direction of the case (pitch, yaw, roll; -90 = right, 90 = left), None = CS2's
GUNS = {
    'mpi_ak74n': dict(cls='weapon_galilar', name='MPi-AK-74N'),
    'g3a3': dict(cls='weapon_mp5sd', name='G3A3', swap=[('particles/unified_weapon_fx/uweapon_muzsilenced_subm.vpcf', 'particles/unified_weapon_fx/uweapon_muzflsh_riffle_lrg.vpcf', 'game'), RIFLE_CASE]),
    'mpi_km': dict(cls='weapon_ak47', name='MPi-KM'),
    'g41': dict(cls='weapon_m4a1', name='G41'),
    'mg3': dict(cls='weapon_m249', name='MG3', eject=(60, -90, 0)),                 # its cases fall out below
    'rpd': dict(cls='weapon_negev', name='RPD'),                                    # its arctic: weapon_skins/skin.py on the lab's rpd, 26 Dec
    'ssg69': dict(cls='weapon_ssg08', name='SSG 69'),
    'mosin_pu': dict(cls='weapon_ssg08', name='MOSIN PU', side=2),                  # side: no entry in weapons.vdata, the script puts it on for that side alone (src/09_cfg_own_guns.js LOOK)
    'l96a1': dict(cls='weapon_awp', name='L96A1'),
    'ssg82': dict(cls='weapon_awp', name='SSG 82', side=2),
    'p1': dict(cls='weapon_hkp2000', name='P1', eject=(-23.728098, 90.30484, -.07214)),      # to the left
    'makarov': dict(cls='weapon_glock', name='MAKAROV'),
}
# the G3 stands on the MP5-SD's hands and clips and shoots as the FAMAS did: every number of that entry, but for what belongs to the hands, the reload clip, the name and the burst switch.
# Two values = by weapon mode (burst, silencer): both get the FAMAS's full-auto one. The sound is CS2's own G3 (weapon_g3sg1), a rifle nobody shoots here
AS = {'weapon_mp5sd': ('weapon_famas', {'m_eSilencerType': '"WEAPONSILENCER_NONE"', 'WEAPON_SOUND_SINGLE': 'soundevent:"Weapon_G3SG1.Single"', 'WEAPON_SOUND_SPECIAL1': 'soundevent:"Weapon_G3SG1.Single"'})}
# the flash and the case come from the class's firing clip, not from our model; only the MP5-SD's clips have the silenced one (models/guns/flash_fx.py says more, and what `field` and `tracer` are).
# `probe`: `field` on the G3A3 and, on the Galil's class, the tracer with a green line: one look in CS2 tells both. Never for a build that is played
RIFLE_FLASH = 'particles/unified_weapon_fx/uweapon_muzflsh_riffle_lrg.vpcf'
FLASH = {'field': {'m_szMuzzleFlashParticle': 'resource_name:"%s"' % RIFLE_FLASH, 'm_szMuzzleFlashParticleConfig': '"game"', 'm_bGenerateMuzzleLight': 'true'},
         'tracer': {'m_szTracerParticle': 'resource_name:"particles/coldfront/cf_gun_tracer.vpcf"', 'm_nTracerFrequency': '[ 1, 1 ]'},
         'probe': {'m_szTracerParticle': 'resource_name:"particles/coldfront/cf_gun_tracer_probe.vpcf"', 'm_nTracerFrequency': '1'}}
FLASHES = {'field': {'weapon_mp5sd': 'field'}, 'tracer': {'weapon_mp5sd': 'tracer'}, 'probe': {'weapon_mp5sd': 'tracer', 'weapon_galilar': 'probe'}}
USE = os.environ.get('CF_FLASH', 'tracer')                                              # seen in CS2 on 27 Dec: 'field' shows nothing, 'tracer' does
NOT = set('_base _class m_DefaultLoadoutPosition m_szAnimClass m_szAnimSkeleton m_szName m_szWorldModel m_vecMuzzlePos0 m_bHasBurstMode m_flCycleTimeWhenInBurstMode m_flTimeBetweenBurstShots '
          'm_nPrimaryAmmoType m_nSecondaryAmmoType m_flDisallowAttackAfterReloadStartDuration m_WeaponType m_eSilencerType'.split())
FROM_MONSOON = ('rpd', 'mosin_pu')
if all(os.path.isfile('%s/skins/%s/%s_autumn_%s.png' % (SRC, k, k, c)) for k in GUNS for c in ('color', 'rough', 'metal')): SKINS.append(('camo2', 'autumn'))
rd = lambda p: open(p, 'rb').read()


def put(p, d):
    if os.path.isfile(p) and rd(p) == d: return 0
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(d); return 1


def spec():
    a, b, c = (json.load(open(SRC + '/src/' + f, encoding='utf8')) for f in ('guns_a.json', 'guns_b.json', 'guns_c.json'))      # c: MPi-KM with the measures of CS2's AK-47, SSG 82
    a['guns'].update(b['guns'] | c['guns']); a['bases'].update(c['bases']); return a


def lab(names):
    os.environ['MV_GUNLAB'] = LAB; sys.path.insert(0, GUNLAB); import gun_build as G
    G.R = SRC; G.BW.STOCK = SRC + '/stock'; G.SPEC = spec(); G.DARK_ALREADY = tuple(GUNS); G.FLASH = {}
    for k in names:
        if k not in FROM_MONSOON: G.one(k)


def groups(d, key):
    """the .vmdl with the material groups camo and gold, whatever it had before"""
    d = re.sub(rb'\t{3}\{\r?\n\t{4}_class = "MaterialGroupList"\r?\n.*?\n\t{3}\},\r?\n', b'', d, flags=re.S); m = 'materials/models/weapons/cf/%s/%s' % (key, key); t = lambda n, s: '\t' * n + s + '\n'
    g = t(3, '{') + t(4, '_class = "MaterialGroupList"') + t(4, 'children = ') + t(4, '[') + t(5, '{') + t(6, '_class = "DefaultMaterialGroup"') + t(6, 'remaps = [  ]') + t(6, 'use_global_default = false') + t(6, 'global_default_material = ""') + t(5, '},')
    for s, _ in SKINS: g += t(5, '{') + t(6, '_class = "MaterialGroup"') + t(6, 'name = "%s"' % s) + t(6, 'remaps = ') + t(6, '[') + t(7, '{') + t(8, 'from = "%s.vmat"' % m) + t(8, 'to = "%s_%s.vmat"' % (m, s)) + t(7, '},') + t(6, ']') + t(5, '},')
    g = (g + t(4, ']') + t(3, '},')).encode(); at = b'\t\t\t{\n\t\t\t\t_class = "RenderMeshList"\n'; assert d.count(at) == 1, (key, 'RenderMeshList', d.count(at)); return d.replace(at, g + at)


def bring(names):
    from PIL import Image
    for k in names:
        W = GUNS[k]; root, old = (MONSOON, b'models/weapons/mv/%s/' % k.encode()) if k in FROM_MONSOON else (LAB, b'models/weapons/vn/%s/' % k.encode()); new = b'models/weapons/cf/%s/' % k.encode(); want = {}
        for top in ('models', 'materials/models'):
            s = '%s/%s' % (root, (top[:-6] + old.decode()).strip('/'))
            for f in os.listdir(s):
                if any(f.startswith('%s_%s' % (k, x)) for x in ('camo', 'gold')) or f.endswith('.txt'): continue
                d = rd(s + '/' + f); d = d if f.endswith('.png') else d.replace(old, new)
                if f == k + '.vmdl':
                    for a, b, *cfg in W.get('swap', ()):
                        assert d.count(a.encode()) == 1, (k, a, d.count(a.encode())); d = d.replace(a.encode(), b.encode())
                        if cfg: d, n = re.subn(rb'(name = "%s".*?config = )"\w+"' % re.escape(b.encode()), lambda m: m[1] + b'"%s"' % cfg[0].encode(), d, count=1, flags=re.S); assert n == 1, (k, b)
                    if 'eject' in W: d, n = re.subn(rb'(name = "shell_eject".*?relative_angles = )\[[^\]]*\]', lambda m: m[1] + b'[ %f, %f, %f ]' % W['eject'], d, count=1, flags=re.S); assert n == 1, k
                if f in (k + '.vmdl', k + '_mag.vmdl'): d = groups(d, k)
                want[top[:-6] + new.decode() + f] = d
        mt = 'materials/models/weapons/cf/%s/%s' % (k, k); vm = want[mt + '.vmat']
        for s, a in SKINS:
            v = vm
            for c, mode, small in (('color', 'RGB', 1), ('rough', 'L', 2), ('metal', 'L', 1)):      # as Monsoon: roughness is a texture of its own, half the size
                o = ('%s_%s.png"' % (mt, c)).encode(); assert v.count(o) == 1, (k, o); v = v.replace(o, ('%s_%s_%s.png"' % (mt, s, c)).encode())
                im = Image.open('%s/skins/%s/%s_%s_%s.png' % (SRC, k, k, a, c)).convert(mode); im = im.resize((im.width // small, im.height // small), Image.BOX) if small > 1 else im
                b = io.BytesIO(); im.save(b, 'PNG', compress_level=6); want['%s_%s_%s.png' % (mt, s, c)] = b.getvalue()
            want['%s_%s.vmat' % (mt, s)] = v
        n = sum(put(OUT + '/' + p, d) for p, d in want.items()); have = {os.path.normcase(OUT + '/' + p) for p in want}
        for top in ('models', 'materials/models'):
            q = '%s/%s/weapons/cf/%s' % (OUT, top, k); [os.remove(q + '/' + f) for f in os.listdir(q) if os.path.normcase(q + '/' + f) not in have]
        print('%-10s %2d files, %5.1f MB, %d written' % (k, len(want), sum(map(len, want.values())) / 1e6, n), flush=True)


def block(t, c): a = t.index('\n\t%s = ' % c); return a, t.index('\n\t}', a)
def flat(b): return dict(re.findall(r'\n\t\t(\w+) = ([^\n]+)', b))
def attach(text, name='muzzle_flash'): return [float(x) for x in re.search(r'name = "%s".*?relative_origin = \[([^\]]*)\]' % name, text, re.S)[1].split(',')]


def vdata(_=None):
    t = open(TORCH, encoding='utf-8').read(); S = spec(); log = {}
    for k, W in GUNS.items():
        if 'side' in W: continue
        c = W['cls']; a, b = block(t, c); B = t[a:b]; base = S['bases'][S['guns'][k]['base']]['model']; ch = {}
        if c in AS:
            like, more = AS[c]; F, M = flat(t[slice(*block(t, like))]), flat(B)
            for q in F:
                if q in NOT or q not in M: continue
                v = F[q]; two = re.fullmatch(r'\[ ([^,]+), ([^,]+) \]', v)
                if two and M[q].startswith('['): v = '[ %s, %s ]' % (two[1], two[1])
                if v != M[q]: ch[q] = v
            lost = [q for q in F if q not in M and q not in NOT]; assert not lost, (c, 'has not', lost); ch.update(more)
        mx = attach(open('%s/models/weapons/cf/%s/%s.vmdl' % (OUT, k, k), encoding='utf-8').read())[0] - attach(open('%s/stock/%s.vmdl' % (SRC, base), encoding='utf-8').read())[0]
        ch['m_szWorldModel'] = 'resource_name:"models/weapons/cf/%s/%s.vmdl"' % (k, k); m0 = [float(x) for x in flat(B)['m_vecMuzzlePos0'].strip('[] ').split(',')]; ch['m_vecMuzzlePos0'] = '[ %.3f, %.3f, %.3f ]' % (m0[0] + mx, m0[1], m0[2])
        ch.update(FLASH[FLASHES[USE][c]] if c in FLASHES[USE] else {}); B += '\n'                      # the line break: the last key of a block has none, and its new value was lost (every muzzle, until 27 Dec)
        log[c] = dict(gun=k, name=W['name'], numbers_of=AS.get(c, (c,))[0], keys={})
        for q, v in ch.items():
            m = re.findall(r'(\n\t\t\t?%s = )([^\n]*)' % q, B)
            if not m and q in FLASH['field']: log[c]['keys'][q] = [None, v]; B += '\t\t%s = %s\n' % (q, v); continue      # no gun of CS2 has these
            assert len(m) == 1, (c, q, len(m)); log[c]['keys'][q] = [m[0][1], v]; B = B.replace(m[0][0] + m[0][1] + '\n', m[0][0] + v + '\n', 1)
        t = t[:a] + B[:-1] + t[b:]
    for k, W in GUNS.items():      # for the server's table: who gets another gun in that class (2 = East, 3 = West)
        if 'side' not in W: continue
        O = open('%s/stock/%s.vmdl' % (SRC, S['bases'][S['guns'][k]['base']]['model']), encoding='utf-8').read(); N = open('%s/models/weapons/cf/%s/%s.vmdl' % (OUT, k, k), encoding='utf-8').read(); m0 = [float(x) for x in log[W['cls']]['keys']['m_vecMuzzlePos0'][0].strip('[] ').split(',')]
        log[W['cls']].setdefault('sides', {})[str(W['side'])] = dict(gun=k, name=W['name'], model='models/weapons/cf/%s/%s.vmdl' % (k, k), muzzle='[ %.3f, %.3f, %.3f ]' % (m0[0] + attach(N)[0] - attach(O)[0], m0[1], m0[2]))      # its muzzle; the class entry has the other side's
    flash_fx.write(OUT); put(OUT + '/scripts/weapons.vdata', t.encode('utf-8')); json.dump(log, open(WORK + '/own/guns/weapons.json', 'w', newline='\n'), indent=1)
    for c, w in log.items(): print('%-15s %-11s muzzle %s, %d keys' % (c, w['name'], w['keys']['m_vecMuzzlePos0'][1], len(w['keys'])))


def effects(t): return set(re.findall(r'event_keys = \s*\{\s*name = "(particles/[^"]+)"[^{}]*?config = "(\w+)"', t))


def check(names):
    log = json.load(open(WORK + '/own/guns/weapons.json')); known = set().union(*(effects(open(SRC + '/stock/' + f, encoding='utf-8').read()) for f in os.listdir(SRC + '/stock') if f.endswith('.vmdl')))
    bad = []; new, old = (open(p, encoding='utf-8').read() for p in (OUT + '/scripts/weapons.vdata', TORCH))
    for k in names:
        c = GUNS[k]['cls']; md, mt = ('%s/%smodels/weapons/cf/%s/' % (OUT, x, k) for x in ('', 'materials/')); n = 0
        for d in (md, mt):
            for f in os.listdir(d):
                if f.endswith('.png'): continue
                b = rd(d + f); [bad.append('%s/%s still names %s' % (k, f, x)) for x in ('weapons/vn/', 'weapons/mv/') if x.encode() in b]
                for p in set(re.findall(rb'(?:materials/)?models/weapons/cf/[a-z0-9_/]+\.[a-z]+', b)):
                    n += 1
                    if not os.path.isfile(OUT + '/' + p.decode()): bad.append('%s/%s names %s, which is not there' % (k, f, p.decode()))
        v = rd(md + k + '.vmdl'); G = re.findall(rb'_class = "MaterialGroup"\s+name = "(\w+)"', v); L = v.count(b'_class = "LODGroup"\n')
        bad += ['%s: %s with config %s: no gun of CS2 does that' % (k, *e) for e in effects(v.decode()) - known]
        if G != [s.encode() for s, _ in SKINS]: bad.append('%s: groups %s' % (k, G))
        if L != 4: bad.append('%s: %d LOD groups' % (k, L))
        if 'side' not in GUNS[k]: bad += ['%s: %s is %s in the file, %s in the table' % (c, q, now, v[1]) for q, v in log[c]['keys'].items() for now in re.findall(r'\n\t\t\t?%s = ([^\n]*)' % q, new[slice(*block(new, c))]) or ['missing'] if now != v[1]]
        F, M = flat(old[slice(*block(old, AS.get(c, (c,))[0]))]), flat(new[slice(*block(new, c))]); look = {'m_szWorldModel', 'm_vecMuzzlePos0', *(FLASH[FLASHES[USE][c]] if c in FLASHES[USE] else ())}
        for q in F:
            if q in look or (c in AS and q in NOT): continue
            f, m = F[q], M.get(q)
            if c in AS and f.startswith('[') and f.count(',') == 1: f, m = f.split(',')[0], (m or '').split(',')[0]
            if f != m: bad.append('%s: %s is %s, was %s' % (c, q, m, f))
        print('%-10s %3d names, %d LODs, %s' % (k, n, L, 'numbers of ' + AS.get(c, (c,))[0]))
    ours = {W['cls'] for W in GUNS.values()}; cut = lambda t: re.sub(r'\n\t(%s) = .*?\n\t\}' % '|'.join(ours), '', t, flags=re.S)
    if cut(new) != cut(old): bad.append('weapons.vdata differs outside our classes: run `vdata` again')
    if flash_fx.check(OUT): bad.append('the flash particles')
    if USE == 'probe': bad.append('the test flash is in: run `vdata` again without CF_FLASH=probe')
    [print('PROBLEM', b) for b in bad]; return 1 if bad else 0


if __name__ == '__main__':
    A = sys.argv[1:]; only = A[A.index('--only') + 1].split(',') if '--only' in A else list(GUNS); step = next((a for a in A if a in ('lab', 'in', 'vdata', 'check')), None); rc = 0
    for s, f in (('lab', lab), ('in', bring), ('vdata', vdata), ('check', check)):
        if step in (None, s): rc = f(only) or 0
    sys.exit(rc)
