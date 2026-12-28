"""Seventeen voxel hats for the marines (28 Dec 2026; a server's shop says who wears which, src/cs2/21_hats.js draws them).

  python tools/hats.py <addon_out>

Own drawings: every hat is a few solids in the marines' own voxel grid (1 Doom unit) and in Freedoom's palette, so a hat takes
the same material, light and size as the man under it. Writes models/fdm/hats/<id>.smd + .vmdl. AI-generated (Claude) for skink52.
Axes: +x the way he looks, +y his left, z up; z = 0 is the hat's edge, 4 units under the top of the helmet.
The place of the head in each sprite frame is measured from the marine's models: python tools/hats.py <addon_out> heads
"""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sprites as S

SCALE = .75                                    # the size of all hats (28 Dec 2026, skink52: 25 % smaller than drawn); they are drawn at 1, one cell = one voxel of the marine
SIZE = dict(pumpkin=.85)                        # other than SCALE: at .75 the visor cuts through the pumpkin's face when he aims
R, Z0, Z1 = 20, -12, 28
AX = np.arange(-R, R) + .5; AZ = np.arange(Z0, Z1) + .5
X, Y, Z = np.meshgrid(AX, AX, AZ, indexing='ij'); RAD = np.hypot(X, Y); ANG = np.arctan2(Y, X)
# bright to dark, palette numbers (none of 112..127: those change with a player's colour)
BLACK = [103, 105, 107, 109, 110, 5]; RED = [174, 176, 179, 182, 185, 188]; BLUE = [197, 199, 201, 203, 205, 207]; GOLD = [160, 161, 162, 163, 164, 165]
WHITE = [4, 81, 83, 86, 89, 92]; ORANGE = [214, 216, 217, 219, 221, 222]; BROWN = [66, 68, 70, 72, 74, 76]; TAN = [58, 61, 63, 65, 67, 69]; STEEL = [84, 88, 92, 96, 99, 102]
BONE = [48, 50, 128, 130, 132, 134]; INDIGO = [199, 202, 204, 206, 241, 243]; PINK = [250, 251, 252, 253, 254, 254]; DKRED = [177, 181, 184, 187, 190, 191]; GREEN = [153, 155, 157, 159, 9, 10]; YELLOW = [229, 230, 231, 249, 161, 162]; SLIME = [113, 115, 116, 118, 120, 122]      # (the hats have the first skin only, so the slime stays green)
RAMPS = [BLACK, RED, BLUE, GOLD, WHITE, ORANGE, BROWN, TAN, STEEL, BONE, INDIGO, PINK, DKRED, GREEN, YELLOW, SLIME]
SHADE = [1, 3, 1, 3, 0, 5]                     # +x -x +y -y +z -z: the light comes from the front left above


class Hat:
    def __init__(s): s.c = np.full(X.shape, -1); s.flat = {}; s.lo = {}
    def add(s, mask, ramp, dark=0):
        """solid cells in a ramp; dark: steps darker"""
        s.c = np.where(mask, RAMPS.index(ramp) * 10 + dark, s.c); return s
    def cut(s, mask): s.c = np.where(mask, -1, s.c); return s
    def paint(s, mask, ramp, dark=0): return s.add(mask & (s.c >= 0), ramp, dark)
    def tris(s):
        occ = s.c >= 0; xs = np.nonzero(occ.any((1, 2)))[0]; ys = np.nonzero(occ.any((0, 2)))[0]; zs = np.nonzero(occ.any((0, 1)))[0]
        sl = (slice(xs[0], xs[-1] + 1), slice(ys[0], ys[-1] + 1), slice(zs[0], zs[-1] + 1)); faces = []
        ramp = np.array(RAMPS); r, d = np.maximum(s.c, 0) // 10, np.maximum(s.c, 0) % 10
        for i in range(6): faces.append(ramp[r, np.minimum(d + SHADE[i], 5)][sl])
        return S.mesh_voxels(occ[sl], (AX[sl[0]], AX[sl[1]], AZ[sl[2]]), faces)


def oval(rx, ry, x=0, y=0): return ((X - x) / rx) ** 2 + ((Y - y) / ry) ** 2 <= 1
def between(a, b): return (Z > a) & (Z < b)
def ball(r, x, y, z, k=1): return (X - x) ** 2 + (Y - y) ** 2 + ((Z - z) * k) ** 2 <= r * r
def cone(z0, z1, r0, r1, bend=lambda t: (0, 0)):
    t = np.clip((Z - z0) / (z1 - z0), 0, 1); bx, by = bend(t); r = r0 + (r1 - r0) * t
    return between(z0, z1) & ((X - bx) ** 2 + (Y - by) ** 2 <= r * r)
def dots(h, ramp, places, plus=True):
    """small stars on the outside: (angle in degrees, height)"""
    for a, z in places:
        t = math.radians(a); da = np.abs((ANG - t + math.pi) % (2 * math.pi) - math.pi) * np.maximum(RAD, 1)
        h.paint(((da < 1.6) & (np.abs(Z - z) < .6)) | ((da < .8) & (np.abs(Z - z) < 1.6)) if plus else (da < 1.1) & (np.abs(Z - z) < 1.1), ramp)


def tophat():
    h = Hat().add(oval(14, 13.4) & between(0, 1), BLACK).add((oval(14, 13.4) & ~oval(12.6, 12)) & between(1, 2) & (np.abs(Y) > 5), BLACK)
    h.add(oval(9.6, 9) & between(1, 15), BLACK, 1).add(oval(10.4, 9.8) & between(12, 16), BLACK)
    return h.add(oval(10.2, 9.6) & between(1, 4), RED)
def wizard():
    bend = lambda t: (-9 * t ** 2.4, 3 * t ** 3)
    h = Hat().add(oval(15.5, 15.5) & between(0, 1), INDIGO, 1).add(cone(1, 25, 10, .9, bend), INDIGO).add(oval(10.6, 10.6) & between(1, 3), GOLD)
    dots(h, YELLOW, [(10, 8), (80, 6), (140, 10), (200, 7), (-60, 9), (35, 14), (-20, 18), (170, 15)]); return h
def cowboy():
    up = np.floor((np.abs(Y) / 16.5) ** 3 * 6.5); h = Hat().add(oval(14, 17) & (Z > up) & (Z < up + 1.1) | oval(14, 17) & ~oval(12, 13) & (Z > up - 1) & (Z < up + 1), BROWN)
    h.add(oval(10, 9) & between(0, 9), BROWN).add(oval(9, 7.6) & between(9, 11), BROWN).cut(between(9, 12) & (np.abs(Y) < 1.6) & (X < 7)).cut(between(10, 12) & (X > 3) & (np.abs(Y) > 5))
    return h.add(oval(10.6, 9.6) & between(1, 3), DKRED, 1).paint((X > 9) & (np.abs(Y) < 1.2) & between(1, 3), GOLD)
def party():
    h = Hat().add(cone(1, 19, 8.6, .8), PINK); k = ((ANG / (2 * math.pi) * 4 + Z / 9) % 1)
    h.paint((k < .28), YELLOW).paint((k > .5) & (k < .7), BLUE); h.add(ball(2.7, 0, 0, 20), WHITE); return h.add((RAD < 9.4) & (RAD > 7) & between(0, 1.2), WHITE)
def crown():
    h = Hat().add(oval(10.4, 9.8) & ~oval(8.8, 8.2) & between(0, 5), GOLD, 1); n = 8; a = np.abs(((ANG / (2 * math.pi) * n + .5) % 1) - .5) * 2 * math.pi / n * np.maximum(RAD, 1)
    h.add(oval(10.4, 9.8) & ~oval(8.8, 8.2) & (Z > 4) & (Z < 10) & (a < (10.4 - Z) * .75), GOLD).add(oval(10.9, 10.3) & ~oval(8.8, 8.2) & between(0, 1), GOLD)
    for i in range(n):
        t = 2 * math.pi * i / n; h.add(ball(1.3, 9.6 * math.cos(t), 9 * math.sin(t), 10.4), (RED, BLUE)[i % 2]); da = np.abs((ANG - t + math.pi) % (2 * math.pi) - math.pi) * RAD; h.paint((da < 1.1) & between(2, 4), (BLUE, RED)[i % 2])
    return h
def viking():
    h = Hat().add(ball(10.6, 0, 0, 0, 1.12) & (Z > 0), STEEL).paint((np.abs(Y) < 1.2) & (Z > 2), GOLD, 1).paint((np.abs(X) < 1.2) & (Z > 2), GOLD, 1).add(oval(11, 10.6) & ~oval(9, 8.6) & between(0, 2), GOLD)
    for s in (-1, 1):
        for i in range(26):
            t = i / 25; y = s * (9 + 9 * math.sin(t * 1.75)); z = 4 + 13 * t ** 1.7; h.add(ball(3.1 - 2.2 * t, 0, y, z), BONE, 2 if t < .25 else 1 if t < .6 else 0)
    return h
def propeller():
    h = Hat().add(ball(10.4, 0, 0, 0, 1.3) & (Z > 0), RED); q = np.floor((ANG + math.pi) / (math.pi / 3)).astype(int) % 3
    h.paint(q == 1, YELLOW, 1).paint(q == 2, BLUE).add((X > 8) & oval(15, 8.4) & between(0, 1), BLUE).add((RAD < 1.3) & between(7, 12), STEEL)
    b = between(11, 12) & (np.abs(Y) < 12.2) & (np.abs(X - np.sign(Y) * .9) < 2 + .06 * np.abs(Y)); return h.add(b & (Y > 0), YELLOW).add(b & (Y < 0), RED).add(ball(1.5, 0, 0, 12.4), WHITE)
def pumpkin():
    e = ((X - 1) / 13.4) ** 2 + (Y / 13.8) ** 2 + ((Z + .5) / 10.4) ** 2; rib = np.abs(((ANG / (2 * math.pi) * 10) % 1) - .5)      # (over the whole helmet)
    h = Hat().add((e <= 1) & ~((rib > .41) & (e > .86)), ORANGE).paint(rib > .36, ORANGE, 2).add((np.hypot(X + (Z - 9) * .3, Y) < 2) & between(8, 14), GREEN)
    f = X > 6; ay = np.abs(Y)
    eye = f & (Z > 0) & (Z < 4.5) & (np.abs(ay - 5) < (5 - Z) * .75); nose = f & between(-2, 0) & (ay < 1.1); mouth = f & (Z > -6 + ay * .22) & (Z < -3 + ay * .22) & (ay < 8) & ~((np.floor(ay / 2) % 2 == 1) & (Z > -4.2 + ay * .22))
    return h.paint(eye | nose | mouth, YELLOW)
def tcone():
    h = Hat().add((np.abs(X) < 12) & (np.abs(Y) < 12) & ~((np.abs(X) > 11) & (np.abs(Y) > 11)) & between(0, 2), ORANGE, 1).add(cone(2, 23, 9.6, 1.9), ORANGE)
    return h.paint(between(6, 10) & (RAD < 9), WHITE).paint(between(14, 17) & (RAD < 9), WHITE)
def halo():
    return Hat().add(oval(10.4, 10.4) & ~oval(7.8, 7.8) & between(7, 9), YELLOW)
def horns():
    h = Hat().add(oval(10, 8.9) & ~oval(8, 7) & between(1, 3), DKRED, 3)
    for s in (-1, 1):
        for i in range(24):
            t = i / 23; h.add(ball(3.2 - 2.4 * t, 1 + 4 * math.sin(t * 2.6), s * (6.6 + 4.8 * math.sin(t * 2.2)), 3 + 13 * t), DKRED if t < .45 else RED, 1 if t < .75 else 0)
    return h
def chef():
    h = Hat().add(oval(9.6, 9) & between(0, 7), WHITE, 1); h.add(ball(9.6, 0, 0, 11, 1.4), WHITE)
    for i in range(7): t = 2 * math.pi * i / 7; h.add(ball(5.2, 8.2 * math.cos(t), 8.2 * math.sin(t), 10.6, 1.05), WHITE, i % 2)
    return h.add(ball(6, 0, 0, 14, 1.2), WHITE).paint((RAD > 8) & between(0, 7) & (np.floor((ANG + math.pi) / (2 * math.pi) * 14) % 2 == 0), WHITE, 1)
def pirate():
    h = Hat().add(oval(10, 9.2) & between(0, 8), BLACK, 1); top = 3 + 11.5 * np.sqrt(np.clip(1 - (Y / 17.5) ** 2, 0, 1))
    for s in (1, -1):
        c = s * (10 - (Y / 17.5) ** 2 * 7.5); wall = (np.abs(X - c) < 1.1) & (np.abs(Y) < 17.5) & (Z > 0) & (Z < top); h.add(wall, BLACK).paint(wall & (Z > top - 1.4), GOLD)
    f = X > 7; ay = np.abs(Y)
    skull = (((ay / 4.2) ** 2 + ((Z - 8) / 2.9) ** 2 < 1) | ((ay < 2.6) & between(4, 7))) & f; h.paint(skull, WHITE).paint(f & (np.abs(ay - 1.6) < .9) & between(7, 9), BLACK, 3)
    return h.paint(f & (np.abs(ay - np.abs(Z - 3) * 2.2 - 2) < 1.3) & between(1, 4), WHITE)
def fez():
    h = Hat().add(cone(0, 13, 9.9, 7.4), DKRED).add(oval(1, 1) & between(13, 14), BLACK).add((np.abs(X) < 1) & (Y < .5) & (Y > -9) & between(13, 14), YELLOW, 2)
    return h.add((np.abs(X) < 1) & (Y < -8) & (Y > -10) & between(6, 14), YELLOW, 2).add((np.abs(X) < 1.6) & (Y < -7.6) & (Y > -11) & between(3, 7), YELLOW, 1)
def santa():
    h = Hat()
    for i in range(34):
        t = i / 33; h.add(ball(9.6 * (1 - t) ** .8 + 1.4, -3 * t, 15.5 * t ** 1.5, 3 + 13 * math.sin(min(t * 2.5, 2.75)) ** .9 * (1 if t < .5 else .97)) & (Z > 1), RED)
    return h.add(ball(3.3, -3, 16, 5.6), WHITE).add(oval(11.6, 11) & ~oval(8, 7.4) & between(0, 4), WHITE).cut(oval(11.6, 11) & ~oval(10.6, 10) & (between(0, 1) | between(3, 4)))

def slime(k=0):
    """k: 0 at rest, 1 the other half of its wobble: lower and wider, the drops longer"""
    h = Hat(); r, top = (12.9 + .8 * k, 13.4 - 1.7 * k)
    h.add((((X + .4) / r) ** 2 + (Y / (r + .7)) ** 2 + (np.maximum(Z - 1, 0) / (top - 1)) ** 2 <= 1) & (Z > -1 - (np.sin(ANG * 3 + 1.1) > .2)) & (Z < 14), SLIME, 1)
    h.add(ball(3.4, -2, 1.5, top - .8, 1.1), SLIME, 1)
    for a, low, w in ((50, -9, 3.2), (-72, -11, 3.6), (165, -10, 3.8), (-128, -6, 2.9)):      # (wide enough that they run down outside the helmet)
        t = math.radians(a); x, y = 12 * math.cos(t), 12.4 * math.sin(t); low = low - 1.5 * k if a != 48 else low + k; c = np.hypot(X - x, Y - y); h.add((c < w) & (Z > low + w) & (Z < 5) | ball(w + .5, x, y, low + w), SLIME, 1)
    h.paint(Z < -3, SLIME).paint((Z < 1) & (Z > -3), SLIME, 2).paint((Z > top - 3.5) & (RAD < 8), SLIME)
    f = X > 4; ay = np.abs(Y); e = 6 - k
    h.paint(f & (np.abs(ay - 4) < 1.1) & (Z > e - 2) & (Z < e + 1), BLACK, 5).paint(f & (np.abs(ay - 3.5) < .6) & (Z > e) & (Z < e + 1), WHITE)
    h.paint(f & (ay < 3.1) & (np.floor(Z) == (np.where(ay < 2.1, 1, 2) - k)), BLACK, 5)
    for a, z, w in ((62, 9, 2.4), (62, 6.5, 1.2), (-40, 9.6, 1.2), (-150, 8.6, 1.8)):      # the shine
        t = math.radians(a); da = np.abs((ANG - t + math.pi) % (2 * math.pi) - math.pi) * np.maximum(RAD, 1); h.paint((da < w) & (np.abs(Z - z + k) < .9) & (RAD > 5), WHITE)
    return h

def demon():
    """a hunter's trophy: the head of Freedoom's imp (brown, red crest, yellow eyes) with the upper jaw over his forehead; he looks out under the teeth. Drawn after the sprite TROO"""
    h = Hat().add(((X + 1) / 13) ** 2 + (Y / 12) ** 2 + ((Z - 4) / 9.5) ** 2 <= 1, BROWN, 2).add(((X + 11) / 10) ** 2 + (Y / 8.5) ** 2 + ((Z - 7) / 6.5) ** 2 <= 1, BROWN, 3)
    h.add((((X - 5) / 11) ** 2 + (Y / 9.6) ** 2 <= 1) & between(0, 6), BROWN, 1).cut((Z < 0) | ((Z < 1) & (oval(10, 9))))
    h.paint((X < -2) & (np.floor(X / 2) % 2 == 0) & (Z > 3), BROWN, 1)                                   # (the rings of its neck)
    for s in (-1, 1):
        for i in range(40):                                                                              # the crest: from between the eyes over the brows, up and back
            t = i / 39; h.add(ball(2.5 - 1.5 * t ** 2, 13 - 24 * t ** 1.3, s * (1.5 + 13 * math.sin(t * 1.5)), 9 + 3.5 * math.sin(t * 3) + 9 * t ** 2, 1.1), RED, 0 if t < .8 else 1)
    f = X > 5; ay = np.abs(Y)
    h.paint(f & (ay > 1.6) & (ay < 9) & (Z > 4) & (Z < 9) & (h.c // 10 == RAMPS.index(BROWN)), BLACK, 5)
    h.paint(f & (ay > 2.4) & (ay < 7.4) & (Z > 4.2 + (ay - 2.4) * .4) & (Z < 6.6 + (ay - 2.4) * .4) & (h.c // 10 == RAMPS.index(BLACK)), YELLOW)
    h.paint((X > 3) & between(0, 1), DKRED, 1).paint(f & (np.abs(ay - 1.5) < .8) & between(2, 3), BLACK, 5)      # gums, nostrils
    for a, n, w in ((14, 3, .8), (42, 7, 1.5), (74, 4, 1)):                              # the teeth of the upper jaw
        for s in (-1, 1):
            t = math.radians(a) * s; c = np.hypot(X - 5 - 10 * math.cos(t), Y - 8.8 * math.sin(t)); h.add((c < w * np.clip((Z + n) / n, .35, 1) + .2) & (Z > -n) & (Z < 0), WHITE, 1)
    return h


HATS = dict(tophat=tophat, wizard=wizard, cowboy=cowboy, party=party, crown=crown, viking=viking, propeller=propeller, pumpkin=pumpkin, cone=tcone, halo=halo, horns=horns, chef=chef, pirate=pirate, fez=fez, santa=santa, slime=slime, slime2=lambda: slime(1), demon=demon)



# how far a hat's edge is raised (Doom units) after it was made smaller about the top of the helmet: a brim or a rim no longer goes round the helmet's widest part,
# so it lies where the dome is as narrow as the hat ("fit" measures it); the pumpkin goes down over the head instead
LIFT = dict(tophat=1.5, wizard=1.5, cowboy=1.5, party=1.5, fez=1.5, cone=1.5, horns=1, crown=.5, viking=.5, propeller=.5, chef=.4, pirate=.4, santa=.4, demon=.4, pumpkin=-1.5)


def place(name, p):
    """a point as drawn -> in the model: smaller about the top of the helmet (4 over the edge), then raised"""
    k = SIZE.get(name, SCALE); return p[0] * k, p[1] * k, 4 + (p[2] - 4) * k + LIFT.get(name, 0)


def fit(out):
    """per hat: how much of the helmet stands out on top of a brim or through a wall (in %) for a raise of 0, .5, 1 ...; all seven frames"""
    H, pts = heads(out), []
    for f in 'abcdefg':
        h = H[f.upper()]; P = np.array([[-float(q[2]) - h[0], float(q[1]) - h[1], float(q[3]) / S.ZS - h[2]] for q in (l.split() for l in open('%s/models/fdm/spr/play_%s.smd' % (out, f))) if len(q) == 9 and q[0] == '0'])
        pts.append(np.unique(P[(P[:, 2] > -1.5) & (np.hypot(P[:, 0], P[:, 1]) < 10)].round(1), axis=0))
    P = np.concatenate(pts); P = P[P[:, 2] > .2]
    for name, f in HATS.items():
        o = f().c >= 0; above = np.flip(np.cumsum(np.flip(o, 2), 2), 2) > 0; first = np.where(o.any(2), o.argmax(2), 99); row = []
        for L in np.arange(0, 4.1, .5):
            q = P / 1.0; i = np.floor(q[:, 0] / SCALE + R).astype(int); j = np.floor(q[:, 1] / SCALE + R).astype(int); k = np.floor((q[:, 2] - L - 4) / SCALE + 4 - Z0 - .3).astype(int); ok = k >= 0; k = np.clip(k, 0, o.shape[2] - 1)
            row.append('%4.1f' % (100 * (ok & (k > first[i, j]) & ~above[i, j, k]).mean()))
        print('%-10s' % name, ' '.join(row))


def heads(out):
    """{frame: [forward, left, up]} of the hat's edge in PLAY A..G: the middle of the helmet (Doom units)"""
    res = {}
    for f in 'abcdefg':
        P = []; tri = []
        for l in open('%s/models/fdm/spr/play_%s.smd' % (out, f)):
            q = l.split()
            if len(q) == 9 and q[0] == '0':
                tri.append([-float(q[2]), float(q[1]), float(q[3]) / S.ZS, float(q[6])])
                if len(tri) == 3: P.append(tri); tri = []
        P = np.array(P); top = P[:, 0, 3] > .5; hi = P[..., 2].max(); T = P[top & (P[:, 0, 2] > hi - 3.5)]
        a = np.linalg.norm(np.cross(T[:, 1, :3] - T[:, 0, :3], T[:, 2, :3] - T[:, 0, :3]), axis=1); c = T[..., :2].mean(1); m = np.average(c, axis=0, weights=a)
        for _ in range(4): k = np.hypot(*(c - m).T) < 7.5; m = np.average(c[k], axis=0, weights=a[k])      # (a gun or a shoulder at the same height does not count)
        z = P[..., 2].reshape(-1); front = P[..., 0].reshape(-1)[(z > hi - 10.5) & (z < hi - 7.5) & (np.abs(P[..., 1].reshape(-1) - m[1]) < 4)].max()      # (the visor: 9 units before the middle when he stands straight; the cap alone lies too far back when he aims)
        m[0] = (m[0] + front - 9) / 2; m[1] /= 1.5
        res[f.upper()] = [round(float(m[0]), 1), round(float(m[1]), 1), round(float(hi) - 4, 1)]
    return res


def main():
    out = sys.argv[1]
    if sys.argv[2:] == ['heads']: print(json.dumps(heads(out))); return
    if sys.argv[2:] == ['fit']: fit(out); return
    d = os.path.join(out, 'models/fdm/hats'); os.makedirs(d, exist_ok=True)
    for name, f in HATS.items():
        t = [(place(name, a), place(name, b), place(name, c), n, col) for a, b, c, n, col in f().tris()]; low = min(p[2] for x in t for p in x[:3]); t = S.voxel_tris(t); open(os.path.join(d, name + '.smd'), 'w', newline='\n').write(S.smd_lines(t))
        open(os.path.join(d, name + '.vmdl'), 'w', newline='\n').write(S.VMDL_HEAD % (S.group('DefaultMaterialGroup', None, [('fdm_pal.vmat', 'materials/fdm/pal/pal0.vmat')]), name, 'models/fdm/hats/%s.smd' % name))
        print('%-10s %4d triangles, lowest point %5.1f' % (name, len(t), low))


if __name__ == '__main__': main()
