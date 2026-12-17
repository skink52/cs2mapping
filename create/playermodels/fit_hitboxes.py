"""Re-fit the hit boxes of converted models in place, without reconverting them.

usage: python3 -I fit_hitboxes.py <catalog.json> [--only slug,slug] [--batch N] [--compile]
       python3 -I fit_hitboxes.py --model <model.mdl> --vmdl <converted .vmdl> --template <dir> [--bodygroup part=i]
       python3 -I fit_hitboxes.py <catalog.json> --cover [--only ..] [--batch N] [--dry] [--force] [--compile]
       python3 -I fit_hitboxes.py --cover --model <model.mdl> --vmdl <converted .vmdl> --template <dir> [--bodygroup part=i] [--dry]

--cover: the torso / head cover rule of gmod2cs2.torso_cover (TORSO_HIT_COVER of the head, chest and stomach volume inside the hit
boxes) applied to models converted before it, in place: the vmdl's own capsules (shadow models: on the gm_ joints) are grown, nothing
else changes. The mesh is rebuilt from the source .mdl as the converter builds it (gmod mode on the model's own joints for a shadow
model). A vmdl whose header has a complete hit_cover line is left alone; --force (or a line naming a missing region) first undoes the
capsule changes the line lists, then grows again from the fitted set, so the caps never compound. --dry measures and prints, writes
nothing (no vmdl, no report). Reports go to <work>/reports<_PM_TAG>/<slug>.json (key hit_cover). Refit is not a reconversion: the
shipped head box is kept unless the new head fit holds 5 points more of the head (see docs/creation/gmod-playermodels.md).

The converted models keep the stock agent's hit box set, capsules on CS2's bones. Because a model keeps its own neck length, its head
isn't where a stock agent's is (batch 1: 2.5-3.3 u off), so aiming at the visible head could miss. This moves the head capsule onto the
model's head (measured from its eyeballs; without eyeballs from the head mesh below its top fifth) and the neck capsule half as far,
at most HEAD_HITBOX_MAX (5 u). It always starts from the template's own capsules, so running it again changes nothing.
gmod2cs2.py does the same at conversion; this script is for models converted before that, or after changing the rule.

Prints per model: the shift, how it was measured, and the share of head/chest/stomach/arms/legs mesh points outside every capsule
(see hitboxes.py), and writes them into <work>/reports/<slug>.json. --compile recompiles the changed vmdls.
"""
import json, os, re, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gmod2cs2 as g
import hitboxes
from srcmdl import SrcModel

RC_DEFAULT = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\resourcecompiler.exe'


def section(txt, cls):
    """(start, end) of the '{ _class = "<cls>" ... }' node in a ModelDoc vmdl"""
    i = txt.index('_class = "%s"' % cls)
    s = txt.rindex('{', 0, i)
    depth = 0
    for k in range(s, len(txt)):
        if txt[k] == '{': depth += 1
        elif txt[k] == '}':
            depth -= 1
            if depth == 0: return s, k + 1
    raise ValueError('unbalanced ' + cls)


def rebuild(mdl_path, tpl, choices=None, mode='gmod', scale=None, drop=()):
    """the converted mesh as gmod2cs2.convert builds it (before the jiggle / hair re-weighting, which only moves non-core skin):
    (converter, template on the model's joints, V, weights, triangle sets, their texture names)"""
    m = SrcModel(mdl_path)
    cv = g.Converter(m, tpl, log=lambda s: None); cv.fixed_scale = scale; cv.gjig = {}
    cv.transforms(mode)
    t = tpl
    if mode in ('own', 'ownall', 'ownarms', 'gmod'): t = g.own_template(tpl, cv.own_joints); cv.t = t
    meshes = m.default_meshes(choices)
    fam = m.skins[0]
    tex = lambda me: m.textures[fam[me['material']] if me['material'] < len(fam) else me['material']]
    if drop:
        low = {d.lower() for d in drop}; meshes = [me for me in meshes if tex(me).lower() not in low]
    used, remap, V, N, W = cv.convert_mesh(meshes)
    meshes = [me for me in meshes if len(me['tris'])]
    return cv, t, np.asarray(V, float), W, [remap[me['tris']] for me in meshes], [tex(me) for me in meshes]


def capsule_block(txt, name):
    """(start, end) of the HitboxCapsule block named `name` (from _class to its closing brace)"""
    for mo in re.finditer(r'_class = "HitboxCapsule".*?\}', txt, re.S):
        if re.search(r'name\s*=\s*"%s"' % re.escape(name), mo.group(0)): return mo.span()
    return None


def refit_head(hb, tpl, t, V, W, tris):
    """the head_0 capsule as gmod2cs2 now fits it (fit_head_capsule on the head-weighted skin above the neck, radius x the vmdl's hit
    floor factor, read off the neck capsule: torso_cover never grows neck_0), put in place of the vmdl's when that raises the share of
    the above-neck head skin inside it by 5 points. Returns (hb, info or None)."""
    import hitboxes
    tt = open(tpl.vmdl, encoding='utf-8').read()
    keep = g.head_keep(t, V, W)
    t1, k = g.fit_head_capsule(tt, t, V, W, keep)
    neck = lambda x: next((c[4] for c in hitboxes.capsules(x) if c[0] == 'neck_0'), None)
    floor_k = (neck(hb) or 1.0) / (neck(tt) or 1.0)
    new = next((c for c in hitboxes.capsules(t1) if c[0] == 'head_0'), None)
    old_span = capsule_block(hb, 'head_0')
    if new is None or old_span is None or keep.sum() < 20: return hb, None
    blk = hb[old_span[0]:old_span[1]]
    for kk, v in (('point0', new[2]), ('point1', new[3])):
        blk = re.sub(r'(%s\s*=\s*)\[[^\]]+\]' % kk, lambda m2: '%s[ %s ]' % (m2.group(1), ', '.join('%.3f' % x for x in v)), blk)
    blk = re.sub(r'(radius\s*=\s*)[\d.]+', lambda m2: '%s%.3f' % (m2.group(1), new[4] * floor_k), blk)
    hb2 = hb[:old_span[0]] + blk + hb[old_span[1]:]
    P = V[keep]
    cov = lambda x: float(hitboxes.inside(P, [c for c in hitboxes.world_caps(hitboxes.capsules(x), t.W) if c[0] == 'head_0']).mean())
    c0, c1 = cov(hb), cov(hb2)
    if c1 < c0 + 0.05: return hb, None
    return hb2, {'head_before': round(c0, 3), 'head_after': round(c1, 3), 'head_scale': k, 'radius_floor': round(floor_k, 3)}


HOME_DEFAULT = os.environ.get('PM_HIT_HOME', 'cs2') != 'gm'   # shadow capsules on CS2's joints (gmod2cs2.rehome_hitboxes); PM_HIT_HOME=gm leaves them on the gm_ joints


def cover_one(mdl_path, vmdl_path, tpl, choices=None, scale=None, drop=(), dry=False, force=False):
    """grow the head / torso capsules of a converted vmdl in place (gmod2cs2.torso_cover). Returns the hit_cover report, or None when
    the vmdl already carries a complete hit_cover header line (and not force). force, or a mark with a missing region: the capsule
    changes the mark lists are undone first, so the caps stay relative to the fitted set and a second run gives the same capsules."""
    txt = open(vmdl_path, encoding='utf-8').read()
    mark = g.cover_mark(txt)
    if mark is not None and not mark.get('missing') and not force: return None
    a, b = section(txt, 'HitboxSetList')
    hb = txt[a:b]
    home = g.home_mark(txt)
    shadow = 'gm_' in hb or bool(home)
    cv, t, V, W, sets, names = rebuild(mdl_path, tpl, choices, 'gmod' if shadow else 'rigid', scale, drop)
    if home: hb, _ = g.rehome_hitboxes(hb, t, back=home)       # back onto the gm_ joints the capsules were fitted on
    if mark: hb = g.apply_cover_ops(hb, mark.get('caps', {}), undo=True)
    vg = g.core_groups(cv, t, V, W, sets, names)
    head_refit = None
    if shadow:          # converted before the head fit left long hair out (Fox Miku's head box sat 20 u low): fit it again if that helps
        hb, head_refit = refit_head(hb, tpl, t, V, W, np.vstack(sets))
    hb2, rep = g.torso_cover(hb, t, V, np.vstack(sets), vg)
    if head_refit: rep['head_refit'] = head_refit
    hm = None
    if shadow and (home or HOME_DEFAULT): hb2, hm = g.rehome_hitboxes(hb2, t)
    rep['changed'] = hb2 != txt[a:b]
    if (rep['changed'] or mark is None) and not dry:
        out = txt[:a] + hb2 + txt[b:]
        lines = [l for l in out.split('\n') if not l.startswith('// ' + g.HIT_COVER_MARK) and not l.startswith('// ' + g.HOME_MARK)]
        k = next((i + 1 for i, l in enumerate(lines[:4]) if l.startswith('// ') and 'gmod2cs2' in l), 1)
        lines.insert(k, '// %s %s' % (g.HIT_COVER_MARK, json.dumps({'caps': rep['ops'], 'missing': rep['missing']})))
        if hm: lines.insert(k + 1, '// %s %s' % (g.HOME_MARK, json.dumps(hm)))
        out = '\n'.join(lines)          # 'changed' stays the capsules' (a new header line alone needs no recompile)
        if out != txt: open(vmdl_path, 'w', encoding='utf-8', newline='\n').write(out)
    return rep


def fit_one(mdl_path, vmdl_path, tpl, choices=None, mode='rigid'):
    if 'gm_' in open(vmdl_path, encoding='utf-8').read().split('HitboxSetList', 1)[-1][:20000]:
        # a shadow model's capsules are fitted to its own joints (gmod2cs2 shadow hitboxes): rewriting the template's set would undo that
        raise ValueError('shadow-hitbox vmdl: the head shift is already part of its fit (use --cover for the torso / head cover)')
    m = SrcModel(mdl_path)
    cv = g.Converter(m, tpl, log=lambda s: None); cv.transforms(mode)
    used, remap, V, N, W = cv.convert_mesh(m.default_meshes(choices))
    d, how = g.head_hitbox_shift(cv, tpl, V, W)
    t0 = open(tpl.vmdl, encoding='utf-8').read()
    t1 = g.shift_capsules(g.shift_capsules(t0, tpl, 'head_0', d), tpl, 'neck_0', d * 0.5)
    a, b = section(t1, 'HitboxSetList')
    new_hb = t1[a:b]
    txt = open(vmdl_path, encoding='utf-8').read()
    x, y = section(txt, 'HitboxSetList')
    out = txt[:x] + new_hb + txt[y:]
    changed = out != txt
    if changed: open(vmdl_path, 'w', encoding='utf-8', newline='\n').write(out)
    return {'head_hitbox_shift': [round(float(v), 2) for v in d], 'head_hitbox_from': how,
            'hitbox_fit': hitboxes.fit(tpl, V, W, hitboxes.capsules(new_hb)), 'changed': changed}


def main():
    args = sys.argv[1:]
    opt = lambda k: args[args.index(k) + 1] if k in args else None
    if '--model' in args:
        tpl = g.Template(opt('--template'))
        ch = {k: int(v) for k, v in (b.split('=') for b in [args[i + 1] for i, a in enumerate(args) if a == '--bodygroup'])}
        if '--cover' in args:
            print(json.dumps(cover_one(opt('--model'), opt('--vmdl'), tpl, ch or None, dry='--dry' in args, force='--force' in args), indent=1))
            return
        print(json.dumps(fit_one(opt('--model'), opt('--vmdl'), tpl, ch or None), indent=1))
        return
    import fetch
    cat = json.load(open(args[0], encoding='utf-8'))
    p = fetch.paths(cat)
    out = os.environ.get('PM_OUT', p.get('out')); tpl = g.Template(os.environ.get('PM_TEMPLATE', p.get('template')))
    only = set(opt('--only').split(',')) if opt('--only') else None
    batch = int(opt('--batch')) if opt('--batch') else None
    for it in cat['items']:
        if not it.get('chosen') or (only and it['slug'] not in only) or (batch and it.get('batch') != batch): continue
        slug = it['slug']
        vm = os.path.join(out, 'models', 'player', 'gmod', slug, slug + '.vmdl')
        if not os.path.exists(vm): print('%-22s not converted yet' % slug); continue
        mdl = (os.path.join(p['work'], 'fbx', slug, slug + '.npz') if it.get('fbx')      # a rigged FBX / GLB (fbxprep.py): its prepared .npz
               else os.path.join(p['work'], 'extract', str(it['id']), *it['mdl'].split('/')))
        if '--cover' in args:
            try:
                c = cover_one(mdl, vm, tpl, it.get('bodygroups'), it.get('scale'), () if it.get('fbx') else it.get('drop_materials', ()), '--dry' in args, '--force' in args)
            except Exception as ex:
                print('%-22s FAILED %r' % (slug, ex), flush=True); continue
            if c is None: print('%-22s already covered (hit_cover line in the vmdl)' % slug, flush=True); continue
            print('%-22s %svolume inside before %s after %s moved %s radius x %s length x %s%s%s' % (
                slug, 'head refit %(head_before)s -> %(head_after)s; ' % c['head_refit'] if c.get('head_refit') else '',
                c['before'], c['after'], c['shift'] or '-', c['radius'] or '-', c['length'] or '-', ' SHORT: ' + ','.join('%s (%s)' % kv for kv in c['short'].items()) if c['short'] else '',
                '' if c['changed'] else ' (unchanged)'), flush=True)
            if '--dry' in args: continue
            if '--compile' in args and c['changed']:
                cc = subprocess.run([opt('--rc') or RC_DEFAULT, '-i', vm, '-nop4'], capture_output=True, text=True, errors='replace')
                c['compile_ok'] = ' 1 compiled, 0 failed' in cc.stdout
                if not c['compile_ok']: print('%-22s COMPILE FAILED' % slug, flush=True)
            rp = os.path.join(p['work'], 'reports' + ('_' + os.environ['PM_TAG'] if os.environ.get('PM_TAG') else ''), slug + '.json')
            if not os.path.exists(rp): print('%-22s (no report at %s: hit_cover not recorded)' % (slug, rp), flush=True); continue
            rep = json.load(open(rp, encoding='utf-8')); rep['hit_cover'] = {k: v for k, v in c.items() if k not in ('changed', 'compile_ok')}
            if 'compile_ok' in c: rep['compile'] = dict(rep.get('compile', {}), ok=c['compile_ok'])
            json.dump(rep, open(rp, 'w'), indent=1)
            continue
        try: r = fit_one(mdl, vm, tpl, it.get('bodygroups'))
        except ValueError as ex: print('%-22s skipped: %s' % (slug, ex), flush=True); continue
        hf = r['hitbox_fit']
        print('%-22s head moved %s (%s); outside capsules: head %.0f%% chest %.0f%% legs %.0f%%%s' % (
            slug, r['head_hitbox_shift'], r['head_hitbox_from'], 100 * hf.get('head', 0), 100 * hf.get('chest', 0), 100 * hf.get('legs', 0),
            '' if r['changed'] else ' (unchanged)'), flush=True)
        rp = os.path.join(p['work'], 'reports', slug + '.json')
        if os.path.exists(rp):
            rep = json.load(open(rp, encoding='utf-8')); rep.update({k: v for k, v in r.items() if k != 'changed'})
            if '--compile' in args and r['changed']:
                c = subprocess.run([opt('--rc') or RC_DEFAULT, '-i', vm, '-nop4'], capture_output=True, text=True, errors='replace')
                ok = ' 1 compiled, 0 failed' in c.stdout
                rep['compile'] = dict(rep.get('compile', {}), ok=ok)
                print('%-22s compile %s' % ('', 'OK' if ok else 'FAILED'), flush=True)
            json.dump(rep, open(rp, 'w'), indent=1)


if __name__ == '__main__':
    main()
