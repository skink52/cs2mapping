"""Tests of tools/own_addon.py on small made-up sources: it takes what belongs in an addon, and it finds each kind of mistake.
  python test/test_own_addon.py          AI-generated (Claude) for skink52. Checked offline."""
import contextlib, io, json, os, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT + '/tools'); sys.dont_write_bytecode = True
import own_addon as O
n = bad = 0


def ok(v, t, x=''):
    global n, bad; n += 1
    if not v: bad += 1; print('  FAIL', t, x)


VMAT = 'Layer0\n{\n\tshader "csgo_complex.vfx"\n\tTextureColor "%s"\n\tTextureNormal "materials/default/default_normal.tga"\n}\n'
SMD = 'version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\ntriangles\n%s\n0 0 0 0 0 0 1 0 0\n0 1 0 0 0 0 1 0 0\n0 0 1 0 0 0 1 0 0\nend\n'
VMDL = ('<!-- kv3 encoding:text:version{x} format:modeldoc41:version{y} -->\n{ rootNode = { _class = "RootNode" children = [ { _class = "MaterialGroupList" children = [ { _class = "DefaultMaterialGroup" remaps = [ { from = "%s" to = "materials/cf/a.vmat" } ] use_global_default = false },'
        ' { _class = "MaterialGroup" name = "hurt" remaps = [ { from = "%s" to = "materials/cf/a.vmat" } ] } ] }, { _class = "RenderMeshList" children = [ { _class = "RenderMeshFile" name = "a_lod0" filename = "models/cf/%s" } ] },'
        ' { _class = "BodyGroupList" children = [ { _class = "BodyGroup" name = "wing" children = [ { _class = "BodyGroupChoice" name = "on" meshes = [ "%s" ] }, { _class = "BodyGroupChoice" name = "off" meshes = [  ] } ] } ] } ] } }\n')


def put(p, t): os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf8', newline='\n').write(t)


def source(d, frm='skin.vmat', skin='materials/cf/a.vmat', mesh='a.smd', group='a_lod0', pic='materials/cf/a_color.png'):
    put(d + '/models/cf/a.vmdl', VMDL % (frm, skin, mesh, group)); put(d + '/models/cf/a.smd', SMD % 'skin'); put(d + '/materials/cf/a.vmat', VMAT % pic); put(d + '/materials/cf/a_color.png', 'x'); put(d + '/notes.txt', 'no'); put(d + '/models/cf/a.json', '{}')


def run(st, src, *a):
    old = O.SOURCES; O.SOURCES = {k: (v, 'addon') for k, v in src.items()}; b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b): rc = O.main(['--stage', st, *a])
    finally: O.SOURCES = old
    return rc, json.load(open(st + '/own_addon.json')), b.getvalue()


T = tempfile.mkdtemp(prefix='cf_own_').replace('\\', '/')
try:
    source(T + '/good'); rc, j, t = run(T + '/s1', {'good': T + '/good', 'later': T + '/none'})
    ok(rc == 0 and not j['errors'], 'a whole source passes', j['errors']); ok(j['files'] == 4 and not os.path.exists(T + '/s1/own_addon/notes.txt'), 'only content files are taken', j['files']); ok('not there' in t, 'a source that is not there is said')
    ok(open(T + '/s1/own_compile_list.txt').read().split() == ['materials/cf/a.vmat', 'models/cf/a.vmdl'], 'materials first, then models', open(T + '/s1/own_compile_list.txt').read())
    os.remove(T + '/good/models/cf/a.vmdl'); rc, j, t = run(T + '/s1', {'good': T + '/good'}); ok(not os.path.exists(T + '/s1/own_addon/models/cf/a.vmdl'), 'what the source has no more goes from the stage')
    for name, kw, word in (('gone', dict(pic='materials/cf/b_color.png'), 'b_color.png is missing'), ('mesh', dict(mesh='b.smd'), 'b.smd is missing'), ('skin', dict(skin='skin'), 'not a material of the default skin'), ('group', dict(group='b_lod0'), 'names mesh b_lod0'),
                           ('remap', dict(frm='other.vmat'), 'goes nowhere')):
        source(T + '/' + name, **kw); rc, j, t = run(T + '/s2', {name: T + '/' + name}); ok(rc == 1 and any(word in e for e in j['errors']), 'found: ' + name, j['errors'])
    source(T + '/one'); source(T + '/two'); rc, j, t = run(T + '/s3', {'one': T + '/one', 'two': T + '/two'}); ok(rc == 0, 'the same file from two sources is one file', j['errors'])
    put(T + '/two/materials/cf/a_color.png', 'y'); rc, j, t = run(T + '/s3', {'one': T + '/one', 'two': T + '/two'}); ok(rc == 1 and 'not the same file' in j['errors'][0], 'two different files with one name', j['errors'])
    put(T + '/one/materials/dev/gray_grid_8.vmat', VMAT % 'materials/cf/a_color.png'); put(T + '/one/materials/cf/x.vmdl', ''); source(T + '/one')
    put(T + '/one/models/cf/a.vmdl', (VMDL % ('skin.vmat', 'materials/cf/a.vmat', 'a.smd', 'a_lod0')).replace('to = "materials/cf/a.vmat"', 'to = "materials/dev/gray_grid_8.vmat"', 1)); os.remove(T + '/one/materials/cf/x.vmdl')
    rc, j, t = run(T + '/s4', {'one': T + '/one'}); ok(rc == 1 and any('hides the game' in e for e in j['errors']), 'a file that would hide one of the game', j['errors'])
    # launchers and torch both bring weapons.vdata: the torch's is taken, and only while the rest of the two files says the same
    V = '{\n\tweapon_mp9 = \n\t{\n\t\tm_iMaxClip1 = %d\n\t}\n\tweapon_taser = \n\t{\n\t\tm_nDamage = %d\n\t}\n}\n'; vd = '/scripts/weapons.vdata'
    put(T + '/la' + vd, V % (1, 500)); put(T + '/to' + vd, V % (1, 0)); src = {'launchers': T + '/la', 'torch': T + '/to'}; rc, j, t = run(T + '/s5', src)
    ok(rc == 0 and 'm_nDamage = 0' in open(T + '/s5/own_addon' + vd).read(), 'the weapons file with the torch wins', j['errors'])
    rc, j, t = run(T + '/s5', dict(reversed(src.items()))); ok(rc == 0 and 'm_nDamage = 0' in open(T + '/s5/own_addon' + vd).read(), 'in either order', j['errors'])
    rc, j, t = run(T + '/s5', src, '--skip', 'torch'); ok(rc == 0 and 'm_nDamage = 500' in open(T + '/s5/own_addon' + vd).read(), 'without the torch the launchers\' file is taken', j['errors'])
    put(T + '/la' + vd, V % (2, 500)); rc, j, t = run(T + '/s5', src); ok(rc == 1 and any('build torch again' in e for e in j['errors']), 'launchers built after the torch are noticed', j['errors'])
    # the own guns' file on top of both, in any order, and only while the rest says the same
    G = V[:-2] + '\tweapon_mp5sd = \n\t{\n\t\tm_nDamage = 30\n\t}\n}\n'; H = V[:-2] + '\tweapon_mp5sd = \n\t{\n\t\tm_nDamage = 28\n\t}\n}\n'
    put(T + '/la' + vd, H % (1, 500)); put(T + '/to' + vd, H % (1, 0)); put(T + '/gu' + vd, G % (1, 0)); src = {'launchers': T + '/la', 'torch': T + '/to', 'guns': T + '/gu'}
    for order in ('launchers torch guns', 'guns torch launchers', 'torch guns launchers', 'launchers guns torch'):
        rc, j, t = run(T + '/s6', {n: src[n] for n in order.split()}); x = open(T + '/s6/own_addon' + vd).read(); ok(rc == 0 and 'm_nDamage = 30' in x and 'm_nDamage = 0' in x, 'the guns\' file wins: ' + order, j['errors'])
    put(T + '/gu' + vd, G % (1, 500)); rc, j, t = run(T + '/s6', src); ok(rc == 1 and any('build guns again' in e for e in j['errors']), 'a torch built after the guns is noticed', j['errors'])
    src = {'launchers': T + '/la', 'torch': T + '/to'}; put(T + '/to' + vd, V % (1, 0))
    put(T + '/la/materials/cf/z.png', 'a'); put(T + '/to/materials/cf/z.png', 'b'); put(T + '/la' + vd, V % (1, 500)); rc, j, t = run(T + '/s5', src); ok(rc == 1 and 'not the same file' in j['errors'][0], 'for any other file the old rule holds', j['errors'])
finally: shutil.rmtree(T)
# our rack is longer than the stand-in: it slides away from a man's spawn, and only then
men = lambda *q: dict(bases=dict(w=dict(spawns=[list(v) for v in q])), flags=[]); r0 = dict(at=[0, 0], yaw=0)
ok(O.rack_at(r0, men((0, 200), (60, 0))) == [0, 0], 'a rack with room stays where the layout has it'); q = O.rack_at(r0, men((0, 40))); ok(q[0] == 0 and -6 < q[1] < 0 and 40 - q[1] >= 26.12 + 17, 'it slides along its length', q); ok(O.rack_at(r0, men((0, -40)))[1] == -q[1], 'and to the other side the same way')
L = json.load(open(ROOT + '/data/layout_blockout.json', encoding='utf8')); D = {r['id']: ((lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5)(O.rack_at(r, L), r['at'])) for r in L['racks']}; print('racks moved:', {k: round(v, 1) for k, v in D.items() if v}); ok(max(D.values()) < 12, 'no rack of the map moves 12 u or more', D)
print('%d of %d FAILED' % (bad, n) if bad else 'all %d checks passed' % n); sys.exit(1 if bad else 0)
