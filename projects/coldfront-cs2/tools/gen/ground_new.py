"""ground_new.py: where the three deliveries of the cloud sessions of January 2027 go into the generator. Each has a switch of its own and is off without it: then the map is the one of this file's neighbours alone.

  COLDFRONT_BANKS2=1    banks2.py (cloud job `bridge`): river banks, ramps to every bridge end, heaps at the feet. Takes the place of approach.py's fill, ground_bridge.cones and wings, and of the moved banks of ground.natural
  COLDFRONT_GROUND2=1   ground2.py and seams.py (cloud job `ground`) with the materials of models/ground/g2_*.py: kerbs, gutters, edge courses, blends. Takes the place of the courses of ground_seam.py and of ground.kerbs.
                        Read by ground2.py itself; COLDFRONT_GROUND2_OUT = folder with ground2.json and the pictures (g2_build.py --out)
  COLDFRONT_BRIDGE2=1   models/bridge/placement.json (cloud job `bridge`): the pieces of the blown bridge as models. Decks and railings of kind `blown` are not drawn then; clips, floors and solids stay

To bring a newer version in: lay banks2.py, seams.py, ground2.py, models/ground/, models/bridge/ over the old ones. NOT ground.py, ground_look.py, ground_mesh.py, ground_own.py, winter.py of the branches: their
changes are merged here by hand. What is called of them: banks2.plan(C), .build(C), .register(); ground2.use(C), .IN, .plan(C, roads), .cut(C, pieces, look), .lift, .normals, .uv, .rows, .fade.
AI-generated (Claude) for skink52. Checked offline."""
import json, math, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
on = lambda name: os.environ.get(name, '0') == '1'
BANKS, BRIDGE = on('COLDFRONT_BANKS2'), on('COLDFRONT_BRIDGE2')
PLACED = os.environ.get('COLDFRONT_BRIDGE2_PLACEMENT', ROOT + '/models/bridge/placement.json')


# ---------------------------------------------------------------- banks2.py
def banks_plan(C):
    """in ground.plan, before any pass asks for a height. -> True when banks2 makes the banks and bridge ends"""
    if not BANKS: return False
    import banks2 as B, own_addon
    R = C.R; B.plan(C); R.water = np.where(R.sheet > np.maximum(R.water, R.sheet0), np.float32(-1e9), R.water)
    if B.BANK_VMAT in own_addon.staged() | own_addon.built(): B.register()
    else: C.note('banks2: %s is not built yet, the banks take the ground\'s own materials' % B.BANK_VMAT.split('/')[-1])
    return True


def off_banks(C, X_, Y, a=24.0, b=110.0):
    """0 on the cells banks2 covers and `a` round them, 1 from `b` on: ground.natural leaves them alone, so that both meshes have one height at the rim"""
    from scipy.ndimage import distance_transform_edt as edt
    out = np.zeros(X_.shape, bool); g = abs(X_[0, 1] - X_[0, 0])
    for r in C.banks2.holes: p = np.asarray(r); lo, hi = p.min(0), p.max(0); out |= (X_ >= lo[0]) & (X_ <= hi[0]) & (Y >= lo[1]) & (Y <= hi[1])
    t = np.clip((edt(~out) * g - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def banks_build(C, surf):
    """after ground.terrain. surf = the height of the sheet without the kerbs ground2 puts on it"""
    if not BANKS: return
    import banks2 as B
    top, C.surf = C.surf, surf
    try: B.build(C)
    finally: C.surf = top


# ---------------------------------------------------------------- ground2.py, seams.py
def seams_plan(C, roads):
    """the plan of ground2, with its strips brought down to the ground where the sheet ends at the cells of banks2: no kerb breaks off in the air there"""
    import shutil, ground2 as G2
    home = ROOT + '/models/ground/out/addon/ground2.json'; f = G2.OUT + '/ground2.json'
    if not os.path.exists(home) or open(home, 'rb').read() != open(f, 'rb').read(): os.makedirs(os.path.dirname(home), exist_ok=True); shutil.copyfile(f, home)      # seams.py looks for the table of snow only there; without it every strip has the wrong share
    P = G2.plan(C, roads)
    if BANKS:
        R = np.array([(*np.min(h, 0), *np.max(h, 0)) for h in C.banks2.holes], float); n = 0
        for t in P.pieces:
            xy = np.asarray(t.xy, float); d = np.hypot(np.maximum(0, np.maximum(R[None, :, 0] - xy[:, :1], xy[:, :1] - R[None, :, 2])), np.maximum(0, np.maximum(R[None, :, 1] - xy[:, 1:], xy[:, 1:] - R[None, :, 3]))).min(1)
            if d.min() < 72 and np.abs(t.dz).max() > .05: t.dz = np.asarray(t.dz, float) * np.clip(d / 72, 0, 1); n += 1
        C.note('seams: %d pieces of kerbs and ridges run down to the rim of the banks' % n)
    return P


# ---------------------------------------------------------------- the pieces of the blown bridge
def placement():
    """the placed pieces, or None when the switch is off or there is no file"""
    if not BRIDGE or not os.path.exists(PLACED): return None
    with open(PLACED, encoding='utf8') as f: return json.load(f)['pieces']


def drawn(b):
    """does ground_bridge.py draw this deck itself?"""
    return b.get('kind') != 'blown' or placement() is None


def bridge_pieces(C):
    """placement.json: pieces = [dict(model, pos, yaw | angles (pitch, yaw, roll), scale, solid, walk_through)], places in the world (models/bridge/walk.py reads the same)"""
    P = placement()
    if P is None:
        if BRIDGE: C.note('RED bridge pieces: %s is missing, the old blown bridge stays' % PLACED)
        return
    n = {}
    for q in P:
        m = q['model'] if q['model'].endswith('.vmdl') else q['model'] + '.vmdl'; m = m if '/' in m else 'models/coldfront/bridge/' + m; a = q.get('angles') or (0, q.get('yaw', 0), 0); k = m.split('/')[-1][:-5]; n[k] = n.get(k, -1) + 1; s = float(q.get('scale', 1)); hit = q.get('solid', True) and not q.get('walk_through')
        C.prop(m, tuple(map(float, q['pos'])), float(a[1]), s, 'bridge/%s%d' % (k, n[k]), solid='6' if hit else '0', tilt=(float(a[0]), float(a[2])))
    C.note('blown bridge: %d pieces of %d models' % (len(P), len(n)))
