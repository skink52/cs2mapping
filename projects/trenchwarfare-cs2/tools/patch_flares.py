"""Star shells (10 Dec 2026): the rigs the script fires over no man's land at night, as one guarded delta patch (chain stage 8f_flares).
Entities only, so an entity compile is enough. Reads the input map (never writes it); writes the patched copy, the guard's target list
and a report.

usage: python tools/patch_flares.py [--in V] [--out V] [--targets T] [--report R] [--no-guard]

Each rig, in vis group tw_flares, parked out of sight high over the battlefield (inside the map's bounds, so a stopped particle never
logs "outside of cell bounds" as IRONFRAME's parked boosters did):
  tw_flare_N        info_particle_system, particles/tw/tw_flare.vpcf (tools/p_flare.py), start_active 0; the script moves it each tick
  tw_flare_light_N  light_omni2, Direct Lighting Dynamic (it moves), shadows on, bounce off, disabled; the script turns it on, scales its
                    brightness (SetBrightnessScale) and moves it with the particle
  tw_flare_pop_N    point_soundevent tw.flare_pop (tools/sounds.py, 10 Dec 2026): the script moves it to the trench and starts it at launch
  tw_flare_burn_N   point_soundevent tw.flare_burn, sourceEntityName tw_flare_N (it follows the star); started at ignition, stopped at the end
The script (src/modules/77_flares.js) keeps at most CONFIG.FLARES.MAX_LIT burning at once: a dynamic shadowed light costs frame rate.
Level: "simulated" (patch_guard --strict); how it looks is only known in CS2 (docs/TESTING.md Y5-Y7). AI-generated (Claude) for skink52.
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

GROUP = 'tw_flares'
RIGS = 4
PARK_Z = 2400.0                                 # over no man's land, under the flight ceiling, inside the map
EFFECT = 'particles/tw/tw_flare.vpcf'
# a magnesium star: cold white; bright enough to light the ground from 500-800 u up at the night exposure (0.45-1.05)
LIGHT = dict(brightness_units='1', brightness='1', directlight='2', castshadows='1', colormode='0', enabled='0', bouncelight='0', shape='0',
             color='236 240 255', brightness_lumens='60000', range='2200')


# patch_sounds.py's point_soundevent keys (make_map.py's set, the order Hammer writes them); sourceEntityName is set per emitter
SND_KEYS = [('startOnSpawn', '0'), ('toLocalPlayer', '0'), ('stopOnNew', '0'), ('saveAndRestore', '0'), ('vscripts', ''), ('parentname', ''),
            ('parentAttachmentName', ''), ('useLocalOffset', '0'), ('local.origin', ''), ('local.angles', ''), ('local.scales', '1 1 1'),
            ('sourceEntityName', ''), ('sourceEntityAttachment', ''), ('entityIndexSelection', '0')]


def snd_keys(name, sound, source=''):
    return dict([('targetname', name), ('soundName', sound)] + [(k, source if k == 'sourceEntityName' else v) for k, v in SND_KEYS])


def park(k): return (-240.0 + 160.0 * (k - 1), 0.0, PARK_Z)


def main(argv=None):
    ap = argparse.ArgumentParser(description='star shell rigs')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8s_start.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'flares', 'mg_trenchwarfare_flares.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_flares: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    old = [e for e in m.entities() if (m.g(e, b'customVisGroup') or b'') == GROUP.encode()]
    if old: sys.exit('patch_flares: the input already has %d %s entities (run it on a chain stage); nothing written' % (len(old), GROUP))
    clash = [n for n in [pre + str(k) for pre in ('tw_flare_', 'tw_flare_light_', 'tw_flare_pop_', 'tw_flare_burn_') for k in range(1, RIGS + 1)]
             if any((m.g(e, b'targetname') or b'') == n.encode() for e in m.entities())]
    if clash: sys.exit('patch_flares: TARGET MISMATCH, nothing written: the names %s are taken' % ', '.join(clash))

    def add(cls, o, keys, ang, why):
        e = m.new_entity(cls, o, keys, angles=ang)
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': cls}, name=keys.get('targetname', ''), why=why))

    for k in range(1, RIGS + 1):
        o = park(k)
        add('info_particle_system', o, dict(targetname='tw_flare_%d' % k, effect_name=EFFECT, start_active='0'), (0, 0, 0), 'star shell flare')
        add('light_omni2', (o[0], o[1], o[2] - 8.0), dict(LIGHT, targetname='tw_flare_light_%d' % k), (90, 0, 0), 'star shell light')
        add('point_soundevent', (o[0], o[1] + 24.0, o[2]), snd_keys('tw_flare_pop_%d' % k, 'tw.flare_pop'), (0, 0, 0), 'star shell launch sound')
        add('point_soundevent', (o[0], o[1] - 24.0, o[2]), snd_keys('tw_flare_burn_%d' % k, 'tw.flare_burn', 'tw_flare_%d' % k), (0, 0, 0), 'star shell burn sound')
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
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    json.dump(dict(tool='tools/patch_flares.py', rigs=RIGS, effect=EFFECT, light=LIGHT, park=[park(k) for k in range(1, RIGS + 1)]), open(rp, 'w'), indent=1)
    # the rigs for the script mock (test/mock.mjs adds them to the deployed map's entities, as it does patch_sounds' emitters)
    ents = []
    for k in range(1, RIGS + 1):
        o = park(k)
        ents += [dict(name='tw_flare_%d' % k, cls='info_particle_system', origin=list(o), angles=[0, 0, 0]),
                 dict(name='tw_flare_light_%d' % k, cls='light_omni2', origin=[o[0], o[1], o[2] - 8.0], angles=[90, 0, 0]),
                 dict(name='tw_flare_pop_%d' % k, cls='point_soundevent', origin=[o[0], o[1] + 24.0, o[2]], angles=[0, 0, 0], soundName='tw.flare_pop'),
                 dict(name='tw_flare_burn_%d' % k, cls='point_soundevent', origin=[o[0], o[1] - 24.0, o[2]], angles=[0, 0, 0], soundName='tw.flare_burn',
                      sourceEntityName='tw_flare_%d' % k)]
    ej = os.path.join(OUT, 'step22', 'patch_flares.entities.json'); os.makedirs(os.path.dirname(ej), exist_ok=True)
    json.dump(dict(tool='tools/patch_flares.py', entities=ents), open(ej, 'w'), indent=1)
    print('patched map: %s (%d bytes); %d star shell rigs; %.1f s' % (outp, n, RIGS, time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_flares: GUARD FAILED')


if __name__ == '__main__':
    main()
