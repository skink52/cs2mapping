"""Missing-asset check (overhaul 2, playtest finding 13: a pink / black checker near the wide western river): every model, material,
particle and post-processing file the map references must exist, with everything it references in turn.

usage: python -I tools/mv_asset_check.py [vmap] [--addon out/addon] [--content <content addon>] [--json out/asset_check.json] [--open-edges]
       default vmap: the live content addon's maps/mg_monsoon.vmap (read only)

What is followed:
- map entities: every key value that names a .vmdl / .vmat / .vpcf / .vpost / .vsndevts (model, material, effect_name, postprocessing,
  skyname, ...); CMapMesh 'materials' (every face material, including tool textures)
- an addon .vmdl (in --addon or the content addon): its material remaps (`to = "..."`) and its mesh / hull SMD files; an addon .vmat: every
  Texture* file it names (png / tga / vtex) and its csgo_environment_blend / layer references
- (W6 fix pass) addon models AND materials whose compiled copy in the game addon is older than the source (a material: its vmat or any
  texture it names in --addon), so a re-written vmat / texture is listed for the assets compile instead of passing silently
- a game asset (not in the addon): looked up in the game's pak01 index (<path>_c); a game .vmdl_c / .vpcf_c is read and every .vmat /
  .vpcf / .vmdl path inside it must exist as well (a model whose material is missing draws the error checker)
An asset is "missing" when neither the addon (source or compiled) nor the game has it. Each missing one is listed with the entities
(classname, targetname, origin) that use it, nearest the river first, so a pink spot can be traced to its file.

--open-edges (overhaul 6 W1, Playtest 7 "invisible faces"): also, per placed model, the open-edge count of its LOD0 single-sided faces and
the share of back faces seen from 26 directions (GPU), and every placed instance of a model that shows them, with the world directions
(tools/mv_open_edges.py models; out/open_edges.json).
Level: reads files only. AI-generated (Claude) for skink52.
"""
import argparse, json, os, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
CONTENT = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\content\csgo_addons\mg_monsoon'
GAME_ADDON = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo_addons\mg_monsoon'
EXT = ('.vmdl', '.vmat', '.vpcf', '.vpost', '.vsndevts', '.vtex')
# (integration pass: also the stock roots agents/ and weapons/, so agents/models/... and weapons/models/... are not cut to models/...;
# the look-behind keeps a match from starting inside a longer path)
RX_REF = re.compile(r'(?<![\w\-])((?:(?:agents|weapons|characters)/)?(?:models|materials|particles|postprocess|lighting|soundevents)/[\w/\.\-]+?\.(?:vmdl|vmat|vpcf|vpost|vsndevts|vtex))', re.I)


class Finder:
    def __init__(self, addon, content):
        self.roots = [r for r in (addon, content, GAME_ADDON) if r and os.path.isdir(r)]
        import vtexread as V
        self.idx = V.index(); self.V = V
        self.memo = {}
        self.addon_used = set()
        self._tex = None

    def game_tex(self, t):
        """a source texture the game ships only compiled: materials/default/default_normal.tga -> default_normal_tga_<hash>.vtex_c"""
        if self._tex is None:
            self._tex = set(re.sub(r'_[0-9a-f]{8}\.vtex_c$', '', k) for k in self.idx if k.endswith('.vtex_c'))
        stem, ext = os.path.splitext(t)
        return (stem + '_' + ext[1:].lower()) in self._tex

    def compiled(self, rel):
        return os.path.isfile(os.path.join(GAME_ADDON, (rel + '_c').replace('/', os.sep)))

    def local(self, rel):
        for r in self.roots:
            for p in (rel, rel + '_c'):
                f = os.path.join(r, p.replace('/', os.sep))
                if os.path.isfile(f): return f
        return None

    def game(self, rel):
        return (rel + '_c') in self.idx or rel in self.idx

    def check(self, rel, chain=()):
        """-> list of (missing path, chain) under rel (empty = rel and all it references exist)"""
        rel = rel.replace('\\', '/').strip()
        if rel.lower().startswith('materials/tools/') or not rel: return []
        if rel in self.memo: return self.memo[rel]
        self.memo[rel] = []                          # cycle guard
        out = []
        f = self.local(rel)
        if f and not f.endswith('_c'):
            txt = open(f, errors='replace').read()
            if rel.endswith('.vmdl'):
                for to in re.findall(r'to = "([^"]+)"', txt): out += self.check(to, chain + (rel,))
                for s in re.findall(r'filename = "([^"]+\.(?:smd|dmx|fbx|obj))"', txt):        # mesh sources (animgraph / skeleton refs are the game's)
                    if not self.local(s): out.append((s, chain + (rel,)))
                self.addon_used.add(rel)
            elif rel.endswith('.vmat'):
                for k, t in re.findall(r'"?(Texture\w*)"?\s+"([^"\[]+)"', txt):
                    if '/' not in t and '.' not in t.strip('0123456789.-'): continue          # a number (g_fTextureNormalContrast1 "2.0"), not a file
                    if not self.local(t) and not self.game(t) and not self.game_tex(t): out.append((t, chain + (rel,)))
                self.addon_used.add(rel)
                for r_ in RX_REF.findall(txt):
                    if r_.endswith(('.vmat', '.vpcf')) and r_ != rel: out += self.check(r_, chain + (rel,))
            elif rel.endswith('.vpcf'):
                for r_ in RX_REF.findall(txt):
                    if r_ != rel: out += self.check(r_, chain + (rel,))
        elif f is None and not self.game(rel):
            out.append((rel, chain))
        elif f is None and rel.endswith('.vmat'):
            # a game material can name textures the game no longer ships (overhaul 2: de_anubis water_falling02.vmat_c names two
            # hr_massive survival_river textures that are not in pak01, so de_anubis/unique/water_wall02 draws the error checker)
            try:
                data = self.V.vpk_read(rel + '_c')
            except Exception:
                data = b''
            for t in set(m.decode('utf-8', 'replace') for m in re.findall(rb'(?<![\w/\.\-])materials/[\w/\.\-]+\.vtex', data)):
                if (t + '_c') not in self.idx: out.append((t, chain + (rel,)))
        elif f is None and rel.endswith(('.vmdl', '.vpcf')):
            try:
                data = self.V.vpk_read(rel + '_c')
            except Exception:
                data = b''
            # a path at a string start only: a compiled model also carries source names inside longer paths
            for r_ in set(m.decode('utf-8', 'replace') for m in re.findall(rb'(?<![\w/\.\-])(?:materials|particles|models)/[\w/\.\-]+\.(?:vmat|vpcf|vmdl)', data)):
                if r_ == rel: continue
                if not self.game(r_) and not self.local(r_): out.append((r_, chain + (rel,)))
                elif r_.endswith(('.vmat', '.vpcf')): out += self.check(r_, chain + (rel,))
        self.memo[rel] = out
        return out


def map_refs(vmap):
    import dmx
    d = dmx.DMX.load(vmap)
    use = defaultdict(list)

    def walk(n):
        for c in n.get('children') or []:
            if c.type == 'CMapEntity':
                ep = c.get('entity_properties'); o = tuple(round(float(v)) for v in c.get('origin'))
                info = (ep.get('classname'), ep.get('targetname') or '', o)
                for k, _t, v in ep.attrs:
                    if isinstance(v, str):
                        for r in RX_REF.findall(v): use[r].append(info)
            elif c.type == 'CMapMesh':
                o = tuple(round(float(v)) for v in (c.get('origin') or (0, 0, 0)))
                md = c.get('meshData')
                mats = md.get('materials') if md is not None and hasattr(md, 'get') else None
                for mname in mats or []:
                    use[mname].append(('mesh', c.get('name') or '', o))
            walk(c)
    walk(d.root.get('world'))
    return use


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('vmap', nargs='?', default=os.path.join(CONTENT, 'maps', 'mg_monsoon.vmap'))
    ap.add_argument('--addon', default=os.path.join(PROJ, 'out', 'addon')); ap.add_argument('--content', default=CONTENT)
    ap.add_argument('--json', default=os.path.join(PROJ, 'out', 'asset_check.json'))
    ap.add_argument('--open-edges', action='store_true', help='overhaul 6 W1: also the open-edge / back-face audit of every placed model')
    a = ap.parse_args(argv)
    use = map_refs(a.vmap)
    F = Finder(a.addon, a.content)
    miss = defaultdict(lambda: dict(chains=set(), users=[]))
    for rel, users in sorted(use.items()):
        for m, chain in F.check(rel):
            e = miss[m]; e['chains'].add(' <- '.join((m,) + tuple(reversed(chain)) if chain else (m,))); e['users'] += users
    try:
        import layout as L
        ry = lambda x: float(L.river_y(x))
        key = lambda u: abs(u[2][1] - ry(u[2][0])) if len(u[2]) > 1 else 1e9
    except Exception:
        key = lambda u: 0
    rep = {}
    for m, e in sorted(miss.items()):
        us = sorted(e['users'], key=key)
        rep[m] = dict(chains=sorted(e['chains']), uses=len(us), first=[list(map(str, u)) for u in us[:8]])
        print('MISSING %s  (%d uses) via %s' % (m, len(us), '; '.join(sorted(e['chains'])[:2])))
        for u in us[:4]: print('    %s %s at %s' % u)
    # addon sources with no compiled copy in the game addon: drawn as the error checker in game until compiled
    stale = sorted(r for r in F.addon_used if not F.compiled(r))
    # compiled addon materials whose compiled textures are gone (a clean-up or a re-bake renamed them): the error checker in game
    broken = []
    for r in sorted(F.addon_used):
        if not r.endswith('.vmat') or not F.compiled(r): continue
        data = open(os.path.join(GAME_ADDON, (r + '_c').replace('/', os.sep)), 'rb').read()
        for t in set(m.decode('utf-8', 'replace') for m in re.findall(rb'(?<![\w/\.\-])(?:materials|models)/[\w/\.\-]+\.vtex', data)):
            if not F.compiled(t) and (t + '_c') not in F.idx: broken.append((r, t))
    for r, t in broken[:40]: print('COMPILED VMAT -> MISSING VTEX %s -> %s' % (r, t))
    for r in stale[:40]: print('NOT COMPILED %s' % r)
    # ov5 fix pass (review 5): compiled, but older than its source in out/addon (a rebuilt LOD chain, a re-thresholded vmdl): the game
    # still draws the old model until it is compiled again. Source time = the newest file in the model's own folder.
    older = []
    for r in sorted(F.addon_used):
        if not r.endswith('.vmdl') or not F.compiled(r): continue
        src = os.path.join(a.addon, r.replace('/', os.sep)); cmp_ = os.path.join(GAME_ADDON, (r + '_c').replace('/', os.sep))
        if not (os.path.exists(src) and os.path.exists(cmp_)): continue
        d_ = os.path.dirname(src)
        t_src = max(os.path.getmtime(os.path.join(d_, f)) for f in os.listdir(d_) if os.path.isfile(os.path.join(d_, f)))
        if t_src > os.path.getmtime(cmp_) + 1.0: older.append(r)
    for r in older[:40]: print('COMPILED COPY OLDER THAN SOURCE %s' % r)
    # overhaul 6 W6 fix pass (review W6-R5): the same for materials: a compiled addon vmat_c older than its source vmat in out/addon or
    # than any texture file it names there (a re-run of mv_ground / mv_waterfall): the game draws the old material until recompiled
    older_m = []
    for r in sorted(F.addon_used):
        if not r.endswith('.vmat') or not F.compiled(r): continue
        src = os.path.join(a.addon, r.replace('/', os.sep)); cmp_ = os.path.join(GAME_ADDON, (r + '_c').replace('/', os.sep))
        if not os.path.isfile(src): continue
        txt = open(src, errors='replace').read()
        fs = [src] + [os.path.join(a.addon, t.replace('/', os.sep)) for _k, t in re.findall(r'"?(Texture\w*)"?\s+"([^"\[]+)"', txt)]
        t_src = max(os.path.getmtime(f) for f in fs if os.path.isfile(f))
        if t_src > os.path.getmtime(cmp_) + 1.0: older_m.append(r)
    for r in older_m[:60]: print('COMPILED MATERIAL OLDER THAN SOURCE %s' % r)
    print('mv_asset_check: %d referenced assets, %d missing, %d addon assets not compiled in the game addon' % (len(use), len(rep), len(stale)))
    print('  %d compiled addon materials name a compiled texture that is not there; %d compiled models and %d compiled materials older than their source (recompile)' % (len(broken), len(older), len(older_m)))
    # 27 Dec: props that CS2 deletes at the start (a prop_dynamic whose compiled model carries prop_data)
    import mv_propdata
    gone, lost = mv_propdata.check(mv_propdata.of_vmap(a.vmap), [GAME_ADDON])
    for c, n, m, o in gone: print('DELETED AT THE START %s %s %s at %s: make it prop_dynamic_override' % (c, n or '(no name)', m, o))
    print('  %d props that CS2 deletes at the start (prop_data)%s' % (len(gone), '; not looked at, no compiled model: %s' % lost[:4] if lost else ''))
    rep = dict(deleted_at_start=[[c, n, m, list(o)] for c, n, m, o in gone], missing=rep, not_compiled=stale, broken_compiled=[list(b) for b in broken], older_than_source=older, materials_older_than_source=older_m)
    if a.open_edges:
        # overhaul 6 W1: per placed model the LOD0 open (boundary) edges of its single-sided faces and the sides it shows back faces to
        # (GPU), then every placed instance of those with the world directions it shows them to (tools/mv_open_edges.py; whether a player
        # can see them from where he walks is check_world 11) -> out/open_edges.json
        import mv_open_edges as OE
        orep, oinst = OE.main_models(['models', a.vmap, '--json', os.path.join(PROJ, 'out', 'open_edges.json')])
        rep['open_edges'] = {m: dict(open=v.get('open'), worst=v.get('worst')) for m, v in orep.items() if v.get('tris')}
    if a.json: json.dump(rep, open(a.json, 'w'), indent=1)
    return 1 if (rep['missing'] or rep['broken_compiled'] or rep['deleted_at_start']) else 0


if __name__ == '__main__':
    sys.exit(main())
