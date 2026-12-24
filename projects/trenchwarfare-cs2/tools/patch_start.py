"""Start cameras (1 Dec 2026, skink52: "the start camera is a bit boring and the players float too"), as one guarded delta patch. Entities
only, so an entity compile is enough. Reads the input map (never writes it); writes the patched copy, the guard's target list and a report.

usage: python tools/patch_start.py [--in V] [--out V] [--targets T] [--report R] [--no-guard] [--twins DIR]
  --twins DIR: only write the dynamic-archetype twins of the dressing models (dyn_models.twin) under DIR and stop

Why they floated: the four anchors stood at lobby floor + 64. Each is a point prefab (game/csgo/maps/prefabs/misc/<class>.vpk, entity lump read
1 Dec 2026): team_select's characters stand 7 u UNDER its origin, the others' at their origin. Cameras: team_select (-24.75, -193.25, 55.6)
looking +y; team intros in front (+x) looking back; end_of_match (32, -300, 32) looking +y, line-up along x at y -90.
24 Dec 2026 (skink52: "possibly we could move the camera into the briefing room so players get to see the rules on the board behind them"):
team_select and both team intros stand in the briefing room now. Team menu: the line-up at y 223..308 between spawns and sand table, the board with the
rules behind it. Team intros: only a fallback (the script sets mp_team_intro_time 0); the line-up at the same place, seen from (-25, 132).
room_plan.py keeps that floor free (check_room.py: CAMERA). The dressing and lights of the old places stay: men pass the chamber, end_of_match uses the hangar.
Where they were (chamber, hangars) and where end_of_match is:
  team_select   the mine chamber where both sides' galleries meet (neutral, lit, flat floor): Germans left / west, British right / east, the
                mine charge between them and the camera. Yaw and place from a search over the characters' feet (4.6 u clear of every
                prop, bodies 26 u off the walls).
  team intros, end_of_match   just inside each side's hangar mouth, the aircraft behind.
Dressing: prop_dynamic twins (static_prop_model on a prop_dynamic: REVIEW_WORLD_1 H2) and dynamic lights (no bake), all in vis group
tw_start. The chamber pieces stand within 30 u of its north wall and are not solid; the hangars are out of play.
Level: "simulated" (patch_guard --strict); how it looks is only known in CS2 (docs/TESTING.md X8). AI-generated (Claude) for skink52.
"""
import argparse, json, os, subprocess, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import dmx                # noqa: E402
import safepath           # noqa: E402

GROUP = 'tw_start'
RZ = -2900.0                                    # the briefing room's floor
CF = -266.0                                     # the chamber's floor
CZ_T, CZ_CT = -5.4, 0.8                         # hangar ground under the line-ups (flat within 0.8 u there)
ANCHORS = {'team_select': ((64.75, 323.25, RZ + 7.0), 0.0),                       # camera (40, 130), 55.6 up, looking at the big board (y 573)
           'terrorist_team_intro': ((10.0, 250.0, RZ), 270.0),
           'counterterrorist_team_intro': ((10.0, 250.0, RZ), 270.0),
           'end_of_match': ((5950.0, 32.0, CZ_CT), 270.0)}
TW = 'models/tw/%s/%s_dyn.vmdl'
WALL = -1280.0                                  # the chamber's north wall
P = []                                          # (model, (x, y, z), (pitch, yaw, roll))


def put(m, x, y, z, yaw=0.0, roll=0.0): P.append((m, (float(x), float(y), float(z)), (0.0, float(yaw), float(roll))))


for i_, x_ in enumerate((-112.0, 14.0, 138.0)):                                     # plank lining on the north wall, behind everyone
    put('revet_planks_a_128', x_, WALL - 5.0, CF + 1.0, (0.0, 0.4, -0.6)[i_])
# west corner: German stores; east: British
put('crate_german', -142, WALL - 22, CF, 4); put('crate_german', -139, WALL - 22, CF + 14.6, -7); put('helmet_stahl', -146, WALL - 20, CF + 29.3, 35)
put('crate_german', -98, WALL - 21, CF, -3); put('tl_lantern', -96, WALL - 21, CF + 14.6, 20)
put('crate_long', 146, WALL - 22, CF, -3); put('crate_long', 144, WALL - 22, CF + 14.6, 6); put('helmet_brodie', 142, WALL - 22, CF + 29.3, 70)
put('crate_shells', 104, WALL - 21, CF, 8); put('tl_lantern', 103, WALL - 21, CF + 12.6, -30)
put('tl_bagpile', 58, WALL - 20, CF, 2); put('tl_bagpile', 56, WALL - 19, CF + 9.4, -5)
put('tl_tools', 22, WALL - 17, CF, 180); put('tl_planks', -44, WALL - 18, CF, 3); put('tl_bucket', -8, WALL - 18, CF, 60)
for x_, y_ in ((0.0, -1380.0), (0.0, -1520.0)): put('tl_lantern', x_ + 2.0, y_, CF + 128.0 - 16.5, 15)   # hung under the roof, at the baked lamps
# hangars: stores behind the line-up, between the aircraft (the CT side; T mirrors x). Behind = deeper into the hangar (+x)
HANG = [('tl_barrel', 5975, -178, 10), ('tl_barrel', 5999, -186, 70), ('crate_long', 5962, -206, 84), ('crate_shells', 5990, -222, 15),
        ('tl_bench', 5968, 18, 92), ('tl_bucket', 5950, 44, 0), ('tl_tools', 5966, -140, 270), ('plotting_table', 6030, -52, 90)]
for s_ in (1, -1):
    z0_ = CZ_CT if s_ > 0 else CZ_T
    for m_, x_, y_, yaw_ in HANG:
        put('crate_german' if (s_ < 0 and m_ == 'crate_long') else m_, s_ * x_, y_, z0_ - 1.0, yaw_ if s_ > 0 else 180 - yaw_)
    put('tl_lantern', s_ * 6026, -44, z0_ - 1.0 + 34.5, 40)
    put('tl_lantern', s_ * 5990, -222, z0_ - 1.0 + 12.6, 10)
    put('helmet_brodie' if s_ > 0 else 'helmet_stahl', s_ * 6036, -62, z0_ + 34.0, 120)
MODELS = sorted({q[0] for q in P})
# lights: (origin, colour, lumens, range)
WARM = '255 190 120'
L = [((-96, WALL - 22, CF + 34), WARM, 420, 190), ((103, WALL - 22, CF + 32), WARM, 420, 190),      # the two crate lanterns: rim light
     ((-64, -1538, CF + 92), '255 205 150', 700, 260)]                                              # key from the camera's left
for s_ in (1, -1):
    z0_ = CZ_CT if s_ > 0 else CZ_T
    L += [((s_ * 6020, -44, z0_ + 58), WARM, 2200, 420), ((s_ * 5770, -160, z0_ + 130), '255 214 170', 2600, 420)]
LIGHT = dict(brightness_units='1', brightness='1', directlight='2', castshadows='0', colormode='0', enabled='1', bouncelight='0', shape='0')


def main(argv=None):
    ap = argparse.ArgumentParser(description='start cameras')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8_fog.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'start', 'mg_trenchwarfare_start.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true'); ap.add_argument('--twins')
    a = ap.parse_args(argv)
    if a.twins:
        sys.path.append(HERE)
        import dyn_models as D
        for n in MODELS: D.twin(D.ADDON, a.twins, 'models/tw/%s/%s.vmdl' % (n, n))
        print('%d twins under %s' % (len(MODELS), a.twins)); return
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_start: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    V.random.seed('patch_start:%08x:%d' % (zlib.crc32(raw) & 0xffffffff, len(raw)))
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    rep = dict(tool='tools/patch_start.py', anchors={})
    old = [e for e in m.entities() if (m.g(e, b'customVisGroup') or b'') == GROUP.encode()]
    if old: sys.exit('patch_start: the input already has %d %s entities (run it on a chain stage); nothing written' % (len(old), GROUP))
    for cls, (o, yaw) in ANCHORS.items():
        es = m.by_class(cls)
        if len(es) != 1: sys.exit('patch_start: TARGET MISMATCH, nothing written: %d %s (want 1)' % (len(es), cls))
        e = es[0]; was = list(m.origin(e)); wa = list(m.g(e, b'angles'))
        dmx.set_(m.E[e], b'origin', dmx.T_V3, [float(v) for v in o]); dmx.set_(m.E[e], b'angles', dmx.T_QANG, [0.0, float(yaw), 0.0])
        T['modify'][str(m.g(e, b'nodeID'))] = dict(i=e, fields=['origin'] + (['angles'] if wa != [0.0, float(yaw), 0.0] else []), why='start camera scene')
        rep['anchors'][cls] = dict(was=was, now=list(o), yaw=yaw)

    def add(cls, o, keys, ang, why):
        e = m.new_entity(cls, o, keys, angles=ang)
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': cls}, name=keys.get('targetname', ''), why=why))

    for i, (n, o, ang) in enumerate(P):
        add('prop_dynamic', o, dict(targetname='tw_start_%02d' % (i + 1), model=TW % (n, n), solid='0', disableshadows='0', rendercolor='255 255 255',
                                    renderamt='255'), ang, 'start scene dressing')
    for i, (o, col, lm, r) in enumerate(L):
        add('light_omni2', o, dict(LIGHT, targetname='tw_start_light_%d' % (i + 1), color=col, brightness_lumens=str(lm), range=str(r)), (90, 0, 0),
            'start scene light')
    counts = {}
    for x in m.entities(): counts[m.cls(x)] = counts.get(m.cls(x), 0) + 1
    for attrs in m.doc.prefix:
        pre = {x[0]: x for x in attrs}
        if b'map_subasset_reference_names' in pre:
            names = sorted(counts)
            pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
            pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
            pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
            T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    rep.update(props=len(P), lights=len(L))
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1); json.dump(rep, open(rp, 'w'), indent=1)
    print('patched map: %s (%d bytes); 4 anchors, %d props, %d lights; %.1f s' % (outp, n, len(P), len(L), time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_start: GUARD FAILED')


if __name__ == '__main__':
    main()
