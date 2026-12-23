"""The close-up trench kit as deployable files (23 Dec 2026), staged in out/step32/addon and out/addon (the gate reads them there), with the deploy list out/step32/deploy_files.txt.
usage: python tools/build_step32.py [--from built folder] [--out project out folder]
  without --from it builds the 35 props of p_trenchkit.py and p_trenchkit_new.py at full size (tools/build_all_props.py, about a quarter of an hour, 4 GB); with --from it takes a folder that has them already
  then, on top of the plain build:
    "room" skin        a fog-free copy *_room.vmat of every atlas (z -2900 lies in the ground mist's height band) and the material group on every model the briefing room uses (kit_plan.py, look_room.py): the same as
                       tools/build_step28.py does for its models. Run this one after it: build_step28 copies four of the rebuilt models (helmets, lantern, tools, bucket) from the addon and would put the first version back
    *_dyn.vmdl         the start scene's dynamic twins of the rebuilt props (tools/dyn_models.py twin): they share the SMD files, whose materials have new names
Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import dyn_models as DM            # noqa: E402
REBUILT = 'helmet_brodie helmet_stahl tl_brazier tl_lantern tl_periscope tl_gong tl_bucket tl_tins tl_tools shell_pile casings ammo_box_mortar'.split()
NEW = ('tk_phone_gb tk_bombs_mills tk_respirator_gb tk_bottle_gb tk_mess_gb tk_rumjar tk_flare_gb tk_cutters tk_sign_gb_gas tk_sign_gb_low tk_phone_de tk_grenades_de tk_gasmask_de tk_bottle_de tk_mess_de tk_flare_de tk_club '
       'tk_sign_de_head tk_sign_de_dugout tk_map_table tk_rifle_rack tk_candle tk_wire_hooks').split()
ROOM = [n for n in REBUILT if n not in ('casings', 'shell_pile', 'ammo_box_mortar')] + NEW; TWINS = ['helmet_brodie', 'helmet_stahl', 'tl_lantern', 'tl_bucket', 'tl_tools']
SKIP = ()      # rebuilt props another branch replaces (its files win): name them here
HEAD = '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "room"\n'


def room_mat(t, name):
    t = re.sub(r'^[ \t]*"?g_bFogEnabled"?.*\n', '', t, flags=re.M); t, n = re.subn(r'([ \t]*shader\s+"[^"]+"[ \t]*\n)', r'\1\tg_bFogEnabled "0"\n', t, count=1); assert n == 1, name
    return '// fog-free copy for the briefing room; made from %s by tools/build_step32.py\n' % name + t


def room_group(t, m):
    """the vmdl's text with a "room" group after the default one: every material's *_room copy"""
    assert '_class = "MaterialGroup"' not in t, m
    k = t.index('"DefaultMaterialGroup"'); tos = sorted(set(re.findall(r'to = "([^"]+\.vmat)"', t[k:t.index('use_global_default', k)]))); e = t.index('},\n', t.index('global_default_material', k)) + 3; assert tos, m
    return t[:e] + HEAD + '\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n' + ''.join('\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n' % (v, v[:-5] + '_room.vmat') for v in tos) + '\t\t\t\t\t\t]\n\t\t\t\t\t},\n' + t[e:], tos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--from', dest='src'); ap.add_argument('--out', default=os.path.join(PROJ, 'out')); a = ap.parse_args()
    S = os.path.join(a.out, 'step32'); ADD = os.path.join(S, 'addon'); names = [n for n in REBUILT + NEW if n not in SKIP]
    if os.path.isdir(ADD): shutil.rmtree(ADD)
    if a.src: src = a.src
    else:
        src = os.path.join(S, 'build'); env = dict(os.environ, TW_OUT=src, TW_KITCACHE=os.path.join(S, 'cache')); r = subprocess.run([sys.executable, '-u', os.path.join(HERE, 'build_all_props.py')] + names + ['--no-preview'], env=env)
        if r.returncode: sys.exit('build_step32: the props did not build (exit %d), nothing staged' % r.returncode)
    rd = lambda rel: open(os.path.join(ADD, *rel.split('/')), encoding='utf-8', newline='').read().replace('\r\n', '\n')
    def wr(rel, t):
        with open(os.path.join(ADD, *rel.split('/')), 'w', encoding='utf-8', newline='\n') as f: f.write(t)
    for n in names:
        d = os.path.join(src, 'models', 'tw', n)
        if not os.path.isfile(os.path.join(d, n + '.vmdl')): sys.exit('build_step32: %s is not built' % n)
        shutil.copytree(d, os.path.join(ADD, 'models', 'tw', n), ignore=lambda q, fs: [f for f in fs if not f.endswith(('.vmdl', '.smd')) or '_dyn' in f])
    used, mats = set(), set()
    for n in names:
        rel = 'models/tw/%s/%s.vmdl' % (n, n); t = rd(rel); used |= set(re.findall(r'to = "([^"]+\.vmat)"', t))
        if n in ROOM: t, v = room_group(t, rel); mats |= set(v); wr(rel, t)
    for v in sorted(used):
        os.makedirs(os.path.dirname(os.path.join(ADD, *v.split('/'))), exist_ok=True); shutil.copyfile(os.path.join(src, *v.split('/')), os.path.join(ADD, *v.split('/'))); t = rd(v)
        for q in set(re.findall(r'"(materials/[^"]+\.png)"', t)): shutil.copyfile(os.path.join(src, *q.split('/')), os.path.join(ADD, *q.split('/')))
        if v in mats: wr(v[:-5] + '_room.vmat', room_mat(t, os.path.basename(v)))
    for n in TWINS: DM.twin(ADD, ADD, 'models/tw/%s/%s.vmdl' % (n, n))
    Ls = sorted(os.path.relpath(os.path.join(d, f), ADD).replace(os.sep, '/') for d, _, fs in os.walk(ADD) for f in fs); miss = []
    for r in Ls:
        if r.endswith(('.vmdl', '.vmat')): miss += ['%s -> %s' % (r, q) for q in re.findall(r'"((?:materials|models)/[^"]+\.(?:vmat|png|smd))"', rd(r)) if not os.path.isfile(os.path.join(ADD, *q.split('/')))]
        d = os.path.join(a.out, 'addon', *r.split('/')); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(os.path.join(ADD, *r.split('/')), d)
    open(os.path.join(S, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write(''.join('%s <- out/step32/addon/%s\n' % (r, r) for r in Ls))
    print('%d props, %d with a "room" skin, %d dynamic twins, %d materials; %d files -> out/step32/deploy_files.txt; missing references: %s' % (len(names), len([n for n in names if n in ROOM]), len(TWINS), len(used), len(Ls), miss or 'none')); return bool(miss)


if __name__ == '__main__': sys.exit(main())
