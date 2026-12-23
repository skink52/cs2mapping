"""Builds everything from nothing: textures, every house of the layout, the river, the single pieces. python build.py [--layout file] [--only id,id] [--no-tex] [--no-kit] -> out/, out/town.json,
parts.json (parts_<layout>.json for another layout). From another program: build.build_town(layout, out).
AI-generated (Claude) for skink52."""
import os, sys, json, time
from concurrent.futures import ProcessPoolExecutor
import tex, export
from town import plan, LAYOUT, HERE
from assemble import house


def one(p):
    h = house(**p['args']); u = {}; j = export.house_files(tex.OUT, 'cf_house_' + p['id'], h, u); tr = [m.tris() for m in h['trim']]; pairs = {m for q in j['shell'] + j['extra'] for m in q['mats']}
    return dict(id=p['id'], file='%s/cf_house_%s.json' % (export.REL, p['id']), hero=p['hero'], at=p['at'], yaw=p['yaw'], z=p['z'], size=p['args']['footprint'], eave=p['args']['eave'], ridge=h['info']['ridge'], facade=p['args']['facade'], side=p['args']['side'], state=p['args'].get('state', 'whole'), front=p['args']['front'], solids=len(j['shell']), shell=h['body'].tris() + h['extra'].tris(), trim=tr, glass=h['glass'].tris(), inside=h['trim'][0].select(tag='inside').tris(), shell_materials=len(pairs), hulls=[q['kind'] for q in h['hulls']], bounds=j['bounds'], rendercolor=j['trim']['rendercolor'] if j['trim'] else None, detail_step=h['info']['eco'],
                points=[q for q in h['parts'] if q['kind'] in ('cat_seat', 'light')], doors=[q for q in h['parts'] if q['kind'] in ('door', 'exit', 'breach')]), u


def numbers(R, used, kit, rv):
    """the README's figures, written from the build so that they cannot go stale"""
    q = [r for r in R if not r['hero']]; tot = lambda k: sum(r['shell'] + r['trim'][k] for r in R); per = lambda k: [r['shell'] + r['trim'][k] for r in q]; m = next((r for r in R if r['id'] == 'S2a'), R[0]); g = sum(r['glass'] > 0 for r in R); sm = sum(r['shell_materials'] for r in R); big = max(q, key=lambda r: r['shell'] + r['trim'][0]); med = lambda v: sorted(v)[len(v) // 2]
    from testall import ruins
    import numpy as np
    rn = [(k, house(**a)) for k, a in ruins(24) if k[:5] != 'ruin_']; kinds = ('burnt', 'collapsed', 'cut', 'lot'); rt = {k: [h['body'].tris() + h['extra'].tris() + h['trim'][0].tris() for n, h in rn if n.endswith(k)] for k in kinds}
    L = ['| | near, LOD0 | from 900 u, LOD1 | from 2,600 u, LOD2 |', '|---|---|---|---|', '| Market house S2a, shell included | %s | %s | %s |' % tuple('{:,}'.format(m['shell'] + t) for t in m['trim']), '| Median house of the town | %s | %s | %s |' % tuple('{:,}'.format(med(per(k))) for k in range(3)), '| Largest house (%s) | %s | %s | %s |' % (big['id'], *('{:,}'.format(big['shell'] + t) for t in big['trim'])), '| Whole town, all %d pieces | %s | %s | %s |' % (len(R), *('{:,}'.format(tot(k)) for k in range(3))), '',
         '- Of the town, %s triangles are shells and dormer roofs (world mesh, no LOD, drawn whenever in view). In play most houses stand at LOD1 and LOD2: about 90,000 to 130,000 triangles if every house were in view at once.' % '{:,}'.format(sum(r['shell'] for r in R)),
         '- Draw calls before any merging by the engine: a house has %.1f material groups on its shell, 1 on its trim, 1 more for glass on %d houses; %d for the whole town. CS2 merges world meshes by material; how far was not measured.' % (sm / len(R), g, sm + len(R) + g),
         '- Materials: %d `.vmat` files (%d colours and surfaces of the shells, one trim, one glass) on two texture sets.' % (len(used) + 2, len(used)), '- Ruins at LOD0, on random footprints: ' + ', '.join('%s %s (at most %s)' % (k, '{:,}'.format(int(np.mean(v))), '{:,}'.format(max(v))) for k, v in rt.items()) + '.', '- Kit: %d single pieces. River: ' % kit + ', '.join('%s %s' % (k.replace('_', ' '), '{:,}'.format(v['shell'] + v['trim'][0])) for k, v in rv.items()) + ' triangles.',
         ] + ['- Over 6,000 triangles: ' + ', '.join('%s %s (%s)' % (r['id'], '{:,}'.format(r['shell'] + r['trim'][0]), 'a stand-in' if r['hero'] else 'open house; {:,} without the window frames on the inside of its rooms'.format(r['shell'] + r['trim'][0] - r['inside'])) for r in R if r['shell'] + r['trim'][0] > 6000) + '.'] * any(r['shell'] + r['trim'][0] > 6000 for r in R)
    p = os.path.join(HERE, 'README.md'); s = open(p, encoding='utf-8').read(); a, b = s.index('<!-- numbers -->'), s.index('<!-- /numbers -->'); open(p, 'w', encoding='utf-8', newline='\n').write(s[:a] + '<!-- numbers -->\n' + '\n'.join(L) + '\n' + s[b:])


def start(out): tex.OUT = out                                # each worker process, on Windows too


def build_town(layout, out=None, only=None, textures=True, kit_too=False):
    """the one call for the map generator: every building of the layout (a path or the loaded JSON) with its state and side, and the river. Writes all files into out;
    out/town.json lists what stands where: file, at, yaw, z. -> (houses, river, materials used, (kit numbers))"""
    import shutil, kit, river, river_layout
    t = time.time(); out = os.path.abspath(out or tex.OUT); tex.OUT = out; L = json.load(open(layout)) if isinstance(layout, (str, os.PathLike)) else layout
    if textures: tex.build(); print('textures %.0f s' % (time.time() - t))
    P = [p for p in plan(L) if not only or p['id'] in only]; used = {}; R = []; RV = []; bad = 0
    if not only: shutil.rmtree(os.path.join(out, export.REL), ignore_errors=True)
    with ProcessPoolExecutor(4, initializer=start, initargs=(out,)) as ex:
        for r, u in ex.map(one, P, chunksize=2): R.append(r); used.update(u)
    for it in river_layout.river(L) if not only else []:
        r, e = river_layout.export_item(out, used, it); RV.append(r); bad += bool(e)
        if e: print(it['id'], '; '.join(e)[:300])
    k = kit.export_kit(out, used) + river.export_river(out, used) if kit_too and not only else (0, 0, {}, 0); export.materials(out, used); keep = ('id', 'file', 'at', 'yaw', 'z', 'state', 'side', 'hero')
    if not only: json.dump(dict(houses=[{q: r[q] for q in keep} for r in R], river=[{q: r[q] for q in ('id', 'kind', 'file', 'at', 'yaw', 'z')} for r in RV]), open(os.path.join(out, 'town.json'), 'w'), indent=1, default=float)
    return R, RV, used, (k[0], k[2], bad + k[1] + k[3])


if __name__ == '__main__':
    A = sys.argv; t = time.time(); lay = A[A.index('--layout') + 1] if '--layout' in A else LAYOUT; only = A[A.index('--only') + 1].split(',') if '--only' in A else None; std = lay == LAYOUT and not only
    R, RV, used, (nk, rv, bad) = build_town(lay, None, only, '--no-tex' not in A, '--no-kit' not in A); T = [sum(r['shell'] for r in R)] + [sum(r['trim'][k] for r in R) for k in range(3)]
    name = 'parts.json' if std else 'parts_%s.json' % os.path.splitext(os.path.basename(lay))[0]
    if not only: json.dump(dict(layout=os.path.basename(lay), totals=dict(houses=len(R), shell=T[0], trim_lod0=T[1], trim_lod1=T[2], trim_lod2=T[3], materials=len(used) + 2, kit_pieces=nk), switch_threshold=export.SWITCH, houses=R, river=RV), open(os.path.join(HERE, name), 'w'), indent=1, default=float)
    if std: numbers(R, used, nk, rv)
    print('%d houses, shell %d + trim %d / %d / %d triangles, %d river pieces, %d kit pieces (%d faults), %d materials, %.0f s -> %s' % (len(R), *T, len(RV), nk, bad, len(used) + 2, time.time() - t, tex.OUT))
