"""play_sound.py: the standing sound of the map (called by play.build): soundscapes by place and looping sounds at the things that make them.

DESIGN section 11 "Places by ear": mill wheel at B, dripping and echo in the Vault, steam at D, a ringing telephone at E, crows and a radio at A, rope against the flagpole at C;
eight loops at most near one man. env_soundscape form: monsoon make_map.py (soundscape 'Nothing' + a sound event); point_soundevent with startOnSpawn. Events cf.amb.* do not exist yet:
build() writes the list of every event the map asks for to <out>/sound_events.json. AI-generated (Claude) for skink52."""
import json
import ctx as X
import shapes as S

# name: (event, heard to, place, height over that place, what it is). Place = ('b' building | 'f' flag | 'w' water point | 'at', id or x, y)
LOOPS = {
    'mill_wheel': ('cf.amb.mill_wheel', 1100, ('b', 'B_sluice'), 40, 'wooden water wheel, slow creak and splash'), 'weir': ('cf.amb.weir', 1300, ('bridge', 'weir'), 0, 'water over the weir'),
    'river_town': ('cf.amb.river', 1000, ('river', -1350, 1290), 10, 'quiet river'), 'vault_drip': ('cf.amb.vault_drip', 520, ('at', 0, 0, -120), 0, 'drops and a long echo'),
    'drain_w': ('cf.amb.drain', 520, ('at', -1290, -1215, -130), 0, 'water in a culvert'), 'drain_e': ('cf.amb.drain', 520, ('at', 1290, 1105, -130), 0, 'water in a culvert'),
    'steam': ('cf.amb.steam', 1000, ('b', 'D_roundhouse'), 60, 'boiler hiss, now and then a valve'), 'rail_hum': ('cf.amb.transformer', 700, ('b', 'D_box'), 60, 'transformer at the signal box'),
    'phone': ('cf.amb.phone', 900, ('b', 'E_guard'), 50, 'a telephone nobody answers, ring and pause'), 'flood_hum': ('cf.amb.transformer', 700, ('b', 'E_hall'), 90, 'floodlight ballast'),
    'crows': ('cf.amb.crows', 1300, ('b', 'A_stable'), 200, 'crows over the yard'), 'radio_farm': ('cf.amb.radio', 520, ('b', 'A_house'), 50, 'radio in the kitchen, a voice in no real language'),
    'halyard': ('cf.amb.halyard', 700, ('f', 'C'), 140, 'rope against the flagpole'), 'clock': ('cf.amb.wind_tower', 800, ('b', 'church_tower'), 300, 'wind in the louvres'),
    'oven': ('cf.amb.oven', 420, ('oven',), 0, 'the oven, still lit'), 'inn_tap': ('cf.amb.drip', 380, ('b', 'N1'), 50, 'a dripping tap'),
    'silo_wind': ('cf.amb.wind_metal', 900, ('b', 'depot'), 200, 'loose sheet metal in the wind'), 'forge': ('cf.amb.canvas', 700, ('b', 'forge'), 160, 'a tarpaulin in the wind')}
IN = 'cf.amb.scape_indoor'
OUTDOOR = (('field', 'cf.amb.scape_field', 9000, (0, 0), 1500), ('town', 'cf.amb.scape_town', 1500, (0, 0), 260), ('yard', 'cf.amb.scape_yard', 1100, ('f', 'D'), 260))
NEAR, MOST = 1.0, 8                       # share of its reach at which a loop counts as heard; loops at most near one man


def place(C, p, up=0.0):
    if p[0] == 'at': return p[1], p[2], p[3] + up
    if p[0] == 'oven':                                                      # before its mouth
        import town_yard as Y
        i = next(i for i, b in enumerate(C.d['buildings']) if b['id'] == Y.OVEN['house']); return Y.oven_spot(float(C.R.bz[i]) + 1)[0].P(0, Y.OVEN['size'][1] + 12, 38)
    if p[0] == 'f': f = next(f for f in C.d['flags'] if f['id'] == p[1]); return (*f['at'], C.surf(*f['at']) + up)
    if p[0] == 'river': w = C.R.water[int((p[2] - C.R.y0) / 8), int((p[1] - C.R.x0) / 8)]; return p[1], p[2], max(float(w), C.surf(p[1], p[2])) + up
    if p[0] == 'bridge':
        b = next(b for b in C.d['bridges'] if b['id'] == p[1]); q = b.get('line') or C.core.poly_of(b); x, y = S.centre([c[:2] for c in q])
        return x, y, max(C.surf(x, y), float(C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)])) + 40 + up
    i = next(i for i, b in enumerate(C.d['buildings']) if b['id'] == p[1]); b = C.d['buildings'][i]; x, y = S.centre(C.core.poly_of(b)); return x, y, float(C.R.bz[i]) + up


def free(C, at, key):
    """the place itself, or free air over the thing that fills it (a closed house body): a sound inside a solid is muffled or silent"""
    x, y, z = at
    for _ in range(40):
        t = C.hit(x, y, z - 4, z + 4, 6, ('world', 'detail'))
        if not t: return x, y, z
        z += 32
    C.note('RED no free place for the sound ' + key); return at


def build(C):
    C.loops, C.scapes = [], []
    for n, (ev, r, p, up, _) in LOOPS.items():
        at = free(C, place(C, p, up), n); C.loops.append((n, ev, r, at))
        C.ent('point_soundevent', at, name='cf_amb_' + n, soundName=ev, startOnSpawn='1', toLocalPlayer='0', stopOnNew='0', saveAndRestore='0')
    def scape(n, ev, r, at):
        C.scapes.append((n, ev, r, at)); C.ent('env_soundscape', at, name='cf_scape_' + n, copy=True, radius=r, soundscape='Nothing', enablesoundevent='1', soundevent=ev, StartDisabled='0')
    for n, ev, r, p, up in OUTDOOR: x, y = p if p[0] != 'f' else place(C, p)[:2]; scape(n, ev, r, free(C, (x, y, C.surf(x, y) + up), n))
    for i, b in enumerate(C.d['buildings']):
        if not b.get('enter'): continue
        p = C.core.poly_of(b); q = S.bounds(p); c, hl, hw, _ = C.core.obb(X.np.array(p, float)); at = S.centre(p)
        if not S.inside(*at, p): at = S.centre(max(S.convex_parts(p), key=lambda t: abs(S.area(t))))
        scape(b['id'], 'cf.amb.scape_barn' if not b.get('upper') and max(hl, hw) > 180 else IN, round(max(hl, hw) * 1.05), free(C, (*at, float(C.R.bz[i]) + 72), b['id']))
    scape('vault', 'cf.amb.scape_cellar', 700, (0, 0, -110))
    for i, w in enumerate(('drain_w', 'drain_e')): scape(w, 'cf.amb.scape_cellar', 520, place(C, LOOPS[w][2]))
    ask = {}
    for e in (n for n in X.vmaplib.new_children if n.type == 'CMapEntity'):
        p = X.G.props_of(e); ev = p.get('soundName') if p.get('classname') == 'point_soundevent' else p.get('soundevent') if p.get('classname') == 'env_soundscape' else None
        if ev and ev.startswith('cf.'): ask.setdefault(ev, []).append(p.get('targetname'))
    why = {v[0]: v[4] for v in LOOPS.values()}; C.events = ask
    with open(C.out + '/sound_events.json', 'w', encoding='utf8') as f:
        json.dump({k: dict(loop=k.startswith('cf.amb.') or k in ('cf.tank_loop', 'cf.bike_loop', 'cf.torch_loop'), asked_by=len(v), first=v[0], what=why.get(k, '')) for k, v in sorted(ask.items())}, f, indent=1)
    C.note('sound: %d loops, %d soundscapes, %d event names -> sound_events.json' % (len(C.loops), len(C.scapes), len(ask)))
