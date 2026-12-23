"""Small props: ammunition, crates, helmets, medical, signs, plotting table, mortar ammo box, Bessonneau hangar."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import geo
from noise import fbm
import shaders as S

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
FONT_SERIF = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
import os as _os
if not _os.path.exists(FONT):        # Windows PC (step 14): the signs were drawn with DejaVu on Linux; this only lets specs() run here
    FONT = next((p for p in ('C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/arial.ttf') if _os.path.exists(p)), FONT)
    FONT_SERIF = next((p for p in ('C:/Windows/Fonts/georgiab.ttf', 'C:/Windows/Fonts/timesbd.ttf') if _os.path.exists(p)), FONT_SERIF)


def text_img(lines, w=512, h=128, color=(0.92, 0.90, 0.85), font=FONT, rough=True, size=None):
    im = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(im)
    n = len(lines)
    fs = size or int(h / (n + 0.4) * 0.8)
    f = ImageFont.truetype(font, fs)
    for i, t in enumerate(lines):
        bb = d.textbbox((0, 0), t, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        sc = min(1.0, (w * 0.92) / max(tw, 1))
        if sc < 1:
            f2 = ImageFont.truetype(font, int(fs * sc)); bb = d.textbbox((0, 0), t, font=f2); tw, th = bb[2] - bb[0], bb[3] - bb[1]
        else:
            f2 = f
        y = (i + 0.5) * h / n - th / 2 - bb[1]
        d.text(((w - tw) / 2 - bb[0], y), t, fill=255, font=f2)
    a = np.asarray(im, np.float32) / 255.0
    if rough:
        # hand-painted: brush streaks and drips
        yy, xx = np.mgrid[0:h, 0:w]
        n1 = fbm(xx * 0.05, yy * 0.05, 1.0, 3, seed=5)
        a = a * np.clip(0.75 + 0.5 * n1, 0, 1)
        a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
    rgba = np.zeros((h, w, 4), np.float32); rgba[..., :3] = color; rgba[..., 3] = a
    return rgba


def cross_img(w=256):
    a = np.zeros((w, w), np.float32)
    c = w // 2; t = w // 8; L = w * 3 // 8
    a[c - t:c + t, c - L:c + L] = 1; a[c - L:c + L, c - t:c + t] = 1
    bg = np.zeros((w, w, 4), np.float32)
    circle = ((np.mgrid[0:w, 0:w] - c) ** 2).sum(0) < (w * 0.47) ** 2
    bg[circle] = (0.85, 0.83, 0.78, 1.0)
    bg[a > 0] = (0.62, 0.08, 0.06, 1.0)
    return bg


def crate(L=30, W=16, H=12, seed=0, mat='wood', lod=0, lid=True):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    # plank sides
    top_charts = []
    sg = 2 if lod == 0 else 1
    for z0 in np.arange(0, H - 0.1, H / 2):
        for yy in (-W / 2 + 0.5, W / 2 - 0.5):
            m.add(geo.plank(L, H / 2 - 0.2, 1.0, mat=mat, seg=sg, div=(3, 1, 1), seed=seed + int(z0 * 3 + yy), R=geo.euler(0, 0, 90),
                            t=(0, yy, z0 + H / 4), tone=rng.rand()))
        for xx in (-L / 2 + 0.5, L / 2 - 0.5):
            m.add(geo.plank(W - 2, H / 2 - 0.2, 1.0, mat=mat, seg=sg, div=(2, 1, 1), seed=seed + int(z0 * 5 + xx), R=geo.euler(90, 0, 90),
                            t=(xx, 0, z0 + H / 4), tone=rng.rand()))
    nb = int(W / 5.5)
    for k in range(nb):
        w = W / nb
        if lid:
            top_charts.append(len(m.charts))
            m.add(geo.plank(L + 0.6, w - 0.3, 1.0, mat=mat, seg=sg, div=(3, 1, 1), seed=seed + 70 + k, t=(0, -W / 2 + w * (k + 0.5), H + 0.1), tone=rng.rand()))
        m.add(geo.plank(L, w - 0.3, 1.0, mat=mat, seg=1, div=(2, 1, 1), seed=seed + 90 + k, t=(0, -W / 2 + w * (k + 0.5), 0.5), tone=rng.rand()))
    # corner battens
    for xx in (-L / 2 + 2, L / 2 - 2):
        for yy in (-W / 2 - 0.4, W / 2 + 0.4):
            m.add(geo.rbox(2.2, 0.8, H, r=0.25, seg=1, mat=mat, part=geo.frame(seed=seed + int(xx + yy)), center=(xx, yy, H / 2)))
    # rope handles on the ends
    if lod == 0:
        for xx in (-L / 2 - 0.9, L / 2 + 0.9):
            th = np.linspace(0, np.pi, 9)
            pts = np.stack([np.full(9, xx) + np.sign(xx) * np.sin(th) * 1.4, np.cos(th) * 4, H * 0.6 - np.sin(th) * 1.5], 1)
            m.add(geo.tube(pts, 0.45, sides=6, mat='rope', part=geo.frame(seed=seed), caps=True))
    return m, top_charts


def shell(seed=0, lod=0, case=True, scale=1.0):
    """18-pdr style round lying along +x: brass case with its rim and primer, painted projectile with a copper driving band and a
    brass fuze (16 Dec 2026: the plain two-part shell read as a toy)"""
    m = geo.Mesh()
    sides = 10 if lod == 0 else 6
    if case:
        cp = [(0.01, 0), (1.9, 0), (1.92, 0.12), (1.92, 0.38), (1.68, 0.45), (1.66, 0.6), (1.65, 9.4), (1.55, 10.8), (1.47, 11.2)]
        m.add(geo.lathe(cp, sides, 'brass', geo.frame(seed=seed)))
        if lod == 0:
            m.add(geo.lathe([(0.01, -0.06), (0.42, -0.06), (0.45, 0.02)], 8, 'copper', geo.frame(seed=seed + 2)))
    pp = [(1.46, 11.0), (1.49, 12.0), (1.49, 12.25)]
    pp += [(1.62, 12.3), (1.62, 12.95), (1.49, 13.0)] if lod == 0 else []
    pp += [(1.49, 16.0), (1.4, 17.6), (1.2, 19.0), (1.0, 19.6)]
    m.add(geo.lathe(pp, sides, 'proj', geo.frame(seed=seed + 1)))
    fz = [(1.0, 19.55), (1.02, 19.9), (0.95, 20.2), (0.85, 20.25), (0.82, 21.0), (0.6, 21.8), (0.3, 22.2), (0.01, 22.3)]
    m.add(geo.lathe(fz, sides, 'brass', geo.frame(seed=seed + 3)))
    m.transform(geo.rot('y', 90), (0, 0, 0), s=scale)
    return m


def wicker_basket(seed=0, lod=0, L=24.0, r=2.6):
    """a German-style wicker shell basket on its side along +x: woven body, a hoop at each end, a rope handle"""
    m = geo.Mesh()
    sides = 14 if lod == 0 else 7
    prof = [(0.01, 0), (r, 0), (r + 0.25, 0.4), (r + 0.25, L - 0.4), (r + 0.05, L)]
    m.add(geo.lathe(prof, sides, 'wicker', geo.frame(seed=seed)))
    m.add(geo.lathe([(r - 0.05, L - 0.1), (r - 0.05, L - 1.6)], sides, 'hole', geo.frame(seed=seed)))      # open end, dark inside
    if lod == 0:
        for z in (1.2, L - 1.2):
            m.add(geo.lathe([(r + 0.25, z - 0.4), (r + 0.45, z - 0.3), (r + 0.45, z + 0.3), (r + 0.25, z + 0.4)], sides, 'wicker', geo.frame(seed=seed + 1)))
        th = np.linspace(0.15, np.pi - 0.15, 9)
        m.add(geo.tube(np.stack([np.zeros(9) + r + 0.35, np.cos(th) * 3.0, L * 0.5 + np.sin(th) * 0.0], 1) * np.array([1, 1, 1]) +
                       np.stack([np.sin(th) * 1.6, np.zeros(9), np.zeros(9)], 1), 0.22, sides=4, mat='rope', part=geo.frame(seed=seed + 2)))
    m.transform(geo.rot('y', 90))
    return m


def shell_pile(seed=0, lod=0):
    """rounds stacked on two battens (3 rows), a wicker basket with a round half drawn out of it, and a few loose ones"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    k = 0
    for xb in (-8.0, 4.0):                                                   # battens under the stack
        m.add(geo.plank(18, 2.2, 1.4, mat='wood', seg=1, div=(2, 1, 1), seed=seed + int(xb), R=geo.euler(90, 0, 0), t=(xb - 2.5, -1.0, 0.7), tone=0.5))
    for row in range(3):
        n = 5 - row
        for i in range(n):
            s = shell(seed + k, lod)
            s.transform(geo.euler(rng.uniform(-3, 3), 0, rng.uniform(0, 360)), (rng.uniform(-0.6, 0.6) - 11, -n * 1.85 + i * 3.7 - 1.0, 1.4 + 1.9 + row * 3.25))
            m.add(s); k += 1
    b = wicker_basket(seed + 70, lod); b.transform(geo.rot('z', 28), (-24.0, -26.0, 2.85)); m.add(b)
    s = shell(seed + 71, lod); s.transform(geo.rot('z', 28), (-24.0 + np.cos(np.radians(28)) * 14, -26.0 + np.sin(np.radians(28)) * 14, 1.6)); m.add(s)
    for i in range(3):
        s = shell(seed + 50 + i, lod, case=(i % 2 == 0))
        s.transform(geo.euler(rng.uniform(0, 360), rng.uniform(-6, 6), rng.uniform(0, 360)), (rng.uniform(-6, 10), rng.uniform(8, 20), 1.6))
        m.add(s)
    return m


def casings(seed=0, lod=0):
    """fired 18-pdr cases thrown out of a gun pit: some crushed at the mouth, sooted inside the mouth, primers struck"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    cp = [(0.01, 0), (1.9, 0), (1.92, 0.12), (1.92, 0.38), (1.68, 0.45), (1.66, 0.6), (1.65, 9.4), (1.55, 10.8), (1.47, 11.2),
          (1.33, 11.2), (1.33, 9.8), (1.5, 1.0), (0.01, 1.0)]
    for i in range(14):
        c = geo.lathe(cp, 10 if lod == 0 else 5, 'brass', geo.frame(seed=seed + i))
        if lod == 0:
            c.add(geo.lathe([(0.01, -0.05), (0.42, -0.05), (0.45, 0.02)], 8, 'copper', geo.frame(seed=seed + 30 + i)))
            if rng.rand() < 0.45:                                           # trodden on: the mouth squashed flat
                k = np.clip((c.V[:, 2] - 6.0) / 5.2, 0, 1) ** 1.5 * rng.uniform(0.3, 0.55)
                c.V[:, 0] *= 1 + k * 0.5; c.V[:, 1] *= 1 - k
            if rng.rand() < 0.3:                                            # a dent in the side
                a0 = rng.uniform(0, 6.28); z0 = rng.uniform(3, 8)
                f = np.exp(-((np.angle(np.exp(1j * (np.arctan2(c.V[:, 1], c.V[:, 0]) - a0))) / 0.5) ** 2) - ((c.V[:, 2] - z0) / 1.3) ** 2) * 0.22
                c.V[:, :2] *= (1 - f)[:, None]
            c.recompute_normals(angle=60)
        if rng.rand() < 0.3:
            c.transform(geo.euler(rng.uniform(0, 360), rng.uniform(-4, 4), 0), (rng.uniform(-24, 24), rng.uniform(-24, 24), 0))
        else:
            c.transform(geo.euler(rng.uniform(0, 360), 90 + rng.uniform(-5, 5), 0), (rng.uniform(-30, 30), rng.uniform(-30, 30), 1.9))
        m.add(c)
    return m


def wicker(c):
    """woven willow: an over-under weave on the part's own axes, weathered and muddy at the bottom"""
    P = c.P
    a = np.arctan2(P[:, 1], P[:, 2]) * 6.0; z = P[:, 0] * 1.6
    weave = 0.5 + 0.5 * np.sin(a * 3.0) * np.sign(np.sin(z * 1.0 + 1e-3)) * np.abs(np.sin(z))
    f = fbm(P[:, 0] * 0.4, P[:, 1] * 0.4, P[:, 2] * 0.4, 3, seed=31)
    col = S.mix(S._c(0.34, 0.25, 0.14), S._c(0.62, 0.50, 0.32), np.clip(weave * 0.8 + 0.2 * f, 0, 1))
    out = dict(color=col.astype(np.float32), rough=np.full(c.n, 0.85, np.float32), metal=np.zeros(c.n, np.float32), height=(0.25 * weave).astype(np.float32))
    cc, r, h, _ = S.mud_layer(c, out['color'], out['rough'], out['height'], top=3, amount=0.7, splash=0.4)
    out.update(color=S.ao_tint(cc, c, 0.4), rough=r, height=h)
    return out


def helmet(kind='brodie', seed=0, lod=0):
    n = 24 if lod == 0 else 10
    if kind == 'brodie':
        prof = [(0.01, 4.9), (2.4, 4.7), (4.2, 3.9), (5.4, 2.4), (6.0, 0.9), (6.2, 0.4), (7.8, 0.05), (8.3, 0.0), (8.3, -0.25), (7.8, -0.15), (6.05, 0.25), (5.85, 0.8), (5.25, 2.2), (4.1, 3.6), (2.3, 4.4), (0.01, 4.6)]
    else:
        prof = [(0.01, 6.4), (2.5, 6.2), (4.5, 5.2), (5.6, 3.6), (5.9, 2.0), (6.0, 0.8), (6.6, -0.6), (7.3, -1.6), (7.2, -1.9), (6.4, -0.9), (5.7, 0.7), (5.6, 2.0), (5.3, 3.4), (4.3, 4.9), (2.4, 5.9), (0.01, 6.1)]
    m = geo.lathe(prof, n, 'helmet', geo.frame(seed=seed))
    if kind != 'brodie':
        V = m.V
        ang = np.arctan2(V[:, 1], V[:, 0])
        # stahlhelm: deeper skirt at the sides and back, shorter visor at the front
        back = np.clip(-np.cos(ang), 0, 1)
        V[:, 2] -= np.where(V[:, 2] < 1.2, 1.4 * back + 0.6 * np.abs(np.sin(ang)), 0)
        V[:, 0] *= 1.08
        m.V = V; m.recompute_normals()
        for s in (-1, 1):
            m.add(geo.lathe([(0.01, -0.3), (0.55, -0.3), (0.55, 0.3), (0.01, 0.3)], 8, 'helmet', geo.frame(seed=seed + 5)).transform(geo.rot('x', 90 * s), (0, s * 5.8, 3.2)))
    else:
        m.V[:, 0] *= 1.12; m.recompute_normals()
    return m


def stretcher(seed=0, lod=0):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    for yy in (-11, 11):
        m.add(geo.tube([(-46, yy, 5), (46, yy, 5)], 1.0, sides=8 if lod == 0 else 5, mat='wood', part=geo.frame(seed=seed + yy)))
    xs = np.linspace(-34, 34, 18); ys = np.linspace(-11, 11, 7)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    Z = 5.2 - 1.6 * np.cos(Y / 11 * np.pi / 2) * np.sin((X + 34) / 68 * np.pi) - 0.3 * fbm(X * 0.1, Y * 0.1, 1, 2, seed=3)
    P = np.stack([X, Y, Z], -1)
    c = geo.surface(P, 'canvas', geo.frame(seed=seed))
    if c.face_normals()[:, 2].mean() < 0: c.F = c.F[:, ::-1]
    c.recompute_normals(); m.add(c)
    under = geo.surface(P - [0, 0, 0.15], 'canvas', geo.frame(seed=seed)); under.F = c.F[:, ::-1].copy(); under.recompute_normals(); m.add(under)
    for xx in (-26, 26):
        for yy in (-11, 11):
            m.add(geo.tube([(xx, yy, 5), (xx, yy, 0.3)], 0.8, sides=6, mat='gunsteel', part=geo.frame(seed=seed)))
    return m


def sign(lines, seed=0, lod=0, w=40, h=12, post_h=60, color=(0.9, 0.88, 0.82), lean=4):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    board_chart = len(m.charts)
    m.add(geo.plank(w, h, 1.2, mat='board', seg=2, div=(4, 1, 1), warp=0.08, seed=seed, R=geo.euler(0, 0, 90), t=(0, -0.2, post_h - h / 2 - 2), tone=0.7))
    zc = post_h - h / 2 - 2
    m.add(geo.decal(0, (-w * 0.47, -0.8, zc - h * 0.44), (1, 0, 0), (0, 0, 1), (w * 0.94, h * 0.88), lift=0.14))
    # the plank's front face (normal -y) chart: rbox face order: +z,-z,+x,-x,+y,-y -> after rotation x90 the -y face was +z
    m.add(geo.tube([(0, 1.6, -6), (0.5, 1.6, post_h + 2)], 1.6, sides=8, mat='wood', part=geo.frame(seed=seed + 1)))
    for k in range(2):
        m.add(geo.tube([(-2.2, 0.6, post_h - h + 2 + k * 6), (2.2, 0.6, post_h - h + 2 + k * 6)], 0.25, sides=4, mat='gunsteel', part=geo.frame(seed=seed)))
    m.transform(geo.euler(0, rng.uniform(-lean, lean), rng.uniform(-lean, lean)))
    return m, board_chart


def table_station(seed=0, lod=0):
    """mortar plotting table: trestle table with a map board and a field telephone"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    top0 = len(m.charts)
    for k in range(5):
        m.add(geo.plank(48, 6.2, 1.2, mat='wood', seg=2, div=(4, 1, 1), warp=0.2, seed=seed + k, t=(0, -12.4 + k * 6.2, 33.4), tone=rng.rand()))
    for xx in (-19, 19):
        for s in (-1, 1):
            m.add(geo.tube([(xx, s * 10, 33), (xx + s * 0.0, s * 13, 0)], 1.1, sides=7, mat='wood', part=geo.frame(seed=seed + int(xx) + s)))
        m.add(geo.tube([(xx, -12, 12), (xx, 12, 12)], 0.9, sides=6, mat='wood', part=geo.frame(seed=seed + 9)))
    # map board
    mapc = len(m.charts)
    m.add(geo.rbox(34, 24, 0.6, r=0.2, seg=1, mat='map', part=geo.frame(seed=seed + 20), center=(-3, 0, 34.4)))
    # field telephone (wooden box, crank, handset)
    m.add(geo.rbox(8, 6, 6, r=0.5, seg=1, mat='wood', part=geo.frame(seed=seed + 30, tone=0.2), center=(17, 6, 37)))
    m.add(geo.tube([(21.1, 6, 38), (22.5, 6, 38), (22.5, 6, 36)], 0.35, sides=5, mat='gunsteel', part=geo.frame(seed=seed)))
    m.add(geo.tube([(14, 3, 40.4), (20, 3, 40.4)], [0.8, 0.8], sides=7, mat='gunsteel', part=geo.frame(seed=seed)))
    # compass / dividers / pencil on the map
    m.add(geo.tube([(-10, 4, 34.9), (2, -3, 34.9)], 0.3, sides=5, mat='wood', part=geo.frame(seed=seed + 40)))
    return m, mapc


def ammo_box(seed=0, lod=0):
    """open crate of trench-mortar bombs (loader station)"""
    m, tops = crate(34, 22, 14, seed=seed, lod=lod, lid=False)
    for i in range(3):
        for j in range(2):
            b = geo.lathe([(0.01, 0), (2.8, 0), (3.0, 1), (3.0, 11), (2.6, 13), (1.2, 13.4), (1.2, 15.5), (0.01, 15.5)], 14 if lod == 0 else 7, 'bomb', geo.frame(seed=seed + i * 3 + j))
            b.transform(geo.rot('y', 90), (-8, -6.5 + i * 6.5, 4 + j * 6.2))
            m.add(b)
    # lid leaning against the crate
    lid = geo.Mesh()
    for k in range(4):
        lid.add(geo.plank(34, 5.2, 1.0, mat='wood', seg=1, div=(3, 1, 1), seed=seed + 300 + k, t=(0, -7.8 + k * 5.3, 0), tone=0.6))
    lid.transform(geo.euler(0, 0, 70), (0, -15, 9)); m.add(lid)
    return m


def hangar(lod=0, seed=0):
    """Bessonneau-style canvas aircraft hangar: wooden lattice trusses, canvas skin, open front at -x"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    L, Wd, Hw, Hr = 760.0, 640.0, 150.0, 300.0
    nb = 7
    xs = np.linspace(-L / 2, L / 2, nb)
    def roof_z(y): return Hw + (Hr - Hw) * (1 - (np.abs(y) / (Wd / 2)) ** 1.0)
    for x in xs:
        # posts and rafters (timber)
        for s in (-1, 1):
            m.add(geo.rbox(6, 6, Hw, r=0.8, seg=1, mat='wood', part=geo.frame(seed=seed + int(x) + s), center=(x, s * Wd / 2, Hw / 2)))
            pts = np.array([[x, s * Wd / 2, Hw + 3], [x, 0, Hr + 3]])
            m.add(geo.tube(pts, 3.0, sides=6, mat='wood', part=geo.frame(seed=seed + int(x) * 3 + s)))
            # lattice diagonals
            for k in range(5):
                y0 = s * Wd / 2 * (1 - k / 5); y1 = s * Wd / 2 * (1 - (k + 1) / 5)
                m.add(geo.tube([[x, y0, roof_z(y0) - 2], [x, y1, roof_z(y1) - 20]], 1.2, sides=4, mat='wood', part=geo.frame(seed=seed + k)))
        m.add(geo.tube([[x, -Wd / 2, Hw - 10], [x, Wd / 2, Hw - 10]], 2.0, sides=6, mat='wood', part=geo.frame(seed=seed + 77)))
    # canvas: roof (two slopes), side walls, back wall; drape between trusses
    ny = 16 if lod == 0 else 6; nx = (nb - 1) * (6 if lod == 0 else 2)
    for s in (-1, 1):
        X, Y = np.meshgrid(np.linspace(-L / 2 - 8, L / 2 + 8, nx + 1), np.linspace(0, s * (Wd / 2 + 12), ny + 1), indexing='ij')
        sag = 6 * np.abs(np.sin((X + L / 2) / (L / (nb - 1)) * np.pi))
        Z = roof_z(np.clip(Y, -Wd / 2, Wd / 2)) + 6 - sag - np.where(np.abs(Y) > Wd / 2, (np.abs(Y) - Wd / 2) * 1.2, 0)
        P = np.stack([X, Y, Z], -1)
        r = geo.surface(P, 'canvas', geo.frame(seed=seed + 100 + s))
        if r.face_normals()[:, 2].mean() < 0: r.F = r.F[:, ::-1]
        r.recompute_normals(); m.add(r)
        ri = geo.surface(P - [0, 0, 0.6], 'canvas_in', geo.frame(seed=seed + 100 + s)); ri.F = r.F[:, ::-1].copy(); ri.recompute_normals(); m.add(ri)
        # side wall
        X, Z = np.meshgrid(np.linspace(-L / 2 - 8, L / 2 + 8, nx + 1), np.linspace(0, Hw + 6, 6 if lod == 0 else 2), indexing='ij')
        Y = s * (Wd / 2 + 8) + s * 4 * np.abs(np.sin((X + L / 2) / (L / (nb - 1)) * np.pi)) * (Z / Hw)
        P = np.stack([X, Y, Z], -1)
        w = geo.surface(P, 'canvas', geo.frame(seed=seed + 200 + s))
        if (w.face_normals()[:, 1] * s).mean() < 0: w.F = w.F[:, ::-1]
        w.recompute_normals(); m.add(w)
        wi = geo.surface(P - [0, s * 0.6, 0], 'canvas_in', geo.frame(seed=seed + 200 + s)); wi.F = w.F[:, ::-1].copy(); wi.recompute_normals(); m.add(wi)
    # back wall (+x) gable
    Y, Z = np.meshgrid(np.linspace(-Wd / 2 - 8, Wd / 2 + 8, ny * 2 + 1), np.linspace(0, 1, 8 if lod == 0 else 3), indexing='ij')
    Z = Z * (roof_z(np.clip(Y, -Wd / 2, Wd / 2)) + 4)
    X = np.full_like(Y, L / 2 + 8) + 3 * np.sin(Y * 0.02) * (Z / Hr)
    P = np.stack([X, Y, Z], -1)
    b = geo.surface(P, 'canvas', geo.frame(seed=seed + 300))
    if b.face_normals()[:, 0].mean() < 0: b.F = b.F[:, ::-1]
    b.recompute_normals(); m.add(b)
    bi = geo.surface(P - [0.6, 0, 0], 'canvas_in', geo.frame(seed=seed + 300)); bi.F = b.F[:, ::-1].copy(); bi.recompute_normals(); m.add(bi)
    # front curtains rolled up at the top of the opening
    m.add(geo.tube([[-L / 2 - 10, -Wd / 2, Hw + 2], [-L / 2 - 10, 0, Hr - 6], [-L / 2 - 10, Wd / 2, Hw + 2]], 7, sides=10, mat='canvas', part=geo.frame(seed=seed + 400)))
    for c in m.charts:
        c['atlas'] = 'canvas' if c['mat'].startswith('canvas') else 'main'
    hulls = []
    for s in (-1, 1):
        hulls.append(np.array([[x, y, z] for x in (-L / 2, L / 2) for y in (s * Wd / 2, s * (Wd / 2 + 10)) for z in (0, Hw)]))
        hulls.append(np.array([[x, y, z] for x in (-L / 2, L / 2) for y in (0, s * (Wd / 2 + 10)) for z in (Hr + 6, Hw - 2)] +
                              [[x, s * (Wd / 2 + 10), Hw - 8] for x in (-L / 2, L / 2)]))
    hulls.append(np.array([[x, y, z] for x in (L / 2, L / 2 + 10) for y in (-Wd / 2, Wd / 2) for z in (0, Hw)]))
    return m, hulls


# ---------------------------------------------------------------- the hangar's outside canvas (23 Dec 2026)
# In CS2 the outside was pale grey-green with a stripe pattern: the stock cloth at 64 u a tile has threads 0.4 u wide (ten times real canvas) with a very strong normal map, tinted nearly
# white, in blue moonlight. Now the outside has its own cloth: tan like the inside but weathered, laid out by position (256 u a tile, wall feet at the lower edge), no repeating thread.
# Only texture coordinates and material names in hangar_lod0.smd change: places, normals, triangles and the five hull files stay (tools/build_step28.py calls hangar_canvas()).
HC = 'materials/models/tw/hangar/hangar_canvas_'; HC_OLD = ('stock_canvas', 'hangar_wall', 'hangar_roof'); HC_TILE = 256.0


def hangar_canvas_smd(text):
    """hangar_lod0.smd with the outside sheets on hangar_wall / hangar_roof; running it twice gives the same file"""
    L = text.replace('\r\n', '\n').split('\n'); i = L.index('triangles') + 1; n = {'hangar_wall': 0, 'hangar_roof': 0}
    while L[i].strip() != 'end':
        if L[i].strip() in HC_OLD:
            w = [L[i + k].split() for k in (1, 2, 3)]; P = np.array([[float(v) for v in q[1:4]] for q in w]); P = np.stack([-P[:, 1], P[:, 0], P[:, 2]], 1); f = np.cross(P[1] - P[0], P[2] - P[0]); f = np.abs(f) / (np.linalg.norm(f) + 1e-9)
            tube = P[:, 0].max() < -382.9 and np.abs(P[:, 0] + 390).max() < 7.2 and P[:, 2].min() > 140 and f[2] < .995 and np.ptp(P[:, 1]) > 100; roof = tube or f[2] > .3; mat = 'hangar_roof' if roof else 'hangar_wall'; n[mat] += 1; L[i] = mat
            for q, p, k in zip(w, P, (1, 2, 3)):
                if roof: uv = (p[0] / HC_TILE, np.hypot(332 - abs(p[1]), (332 - abs(p[1])) * 150 / 320) / HC_TILE)          # u along the ridge, v up the slope from the eave
                else: uv = ((p[0] if f[1] > f[0] else p[1]) / HC_TILE + .37 * (f[0] >= f[1]), p[2] / HC_TILE)               # u along the wall, v from the ground
                L[i + k] = ' '.join(q[:7] + ['%.5f' % uv[0], '%.5f' % uv[1]] + q[9:])
        i += 4
    return '\n'.join(L), n


def hangar_canvas_tex(roof, N=2048):
    """(colour, normal) of weathered canvas, N px = 256 u, seamless; the wall has its mud splashes in the lowest rows"""
    from scipy import ndimage as ND
    R = np.random.RandomState(1917 + roof); y, x = np.mgrid[0:N, 0:N].astype('f4'); u = N / 256.0
    def noise(*s): a = ND.gaussian_filter(R.rand(N, N).astype('f4'), s, mode='wrap'); return (a - a.mean()) / a.std()
    pw = N // 4; pan = (x // pw).astype(int); dx = np.minimum(x % pw, pw - x % pw); k = 1 + .10 * noise(130, 110) + .055 * noise(34, 30) + .06 * noise(190, 7) + .035 * noise(.7, .7) + np.array([-.05, .03, .06, -.03])[pan]
    lap = np.clip(1 - np.abs(x % pw - 5 * u / 8 - 3) / (5 * u / 8), 0, 1); k *= 1 - .22 * np.exp(-(dx / 1.6) ** 2) - .06 * (lap > 0)
    h = 5.0 * noise(70, 60) + 1.6 * noise(110, 16) + 2.2 * np.clip(lap * 3, 0, 1) + .10 * noise(1.3, 1.3)
    for _ in range(2):                                                     # sewn patches
        w_, h_ = R.uniform(14, 24) * u, R.uniform(12, 20) * u; cx, cy = R.uniform(40, 216) * u, R.uniform(100, 190) * u; e = np.minimum(w_ / 2 - np.abs(x - cx), h_ / 2 - np.abs(y - cy)); on = np.clip(e, 0, 2) / 2
        k = k * (1 + .10 * on) * (1 - .25 * np.exp(-((e - 5) / 1.5) ** 2) * ((x + y) % 14 < 8)); h += 1.8 * on
    c = np.array([.152, .102, .046] if not roof else [.138, .094, .045], 'f4')[None, None] * np.clip(k, .45, 1.6)[..., None]      # linear light; mean about sRGB 106 88 58
    z = (N - y) / u; mix = lambda c, col, a: c * (1 - a[..., None]) + np.array(col, 'f4') * a[..., None]
    if not roof:
        up = np.clip(1 - (z - 5 - 4 * noise(26, 20) - 3 * noise(7, 6) - 2 * noise(2.5, 2.5)) / 20, 0, 1); drops = (noise(2.2, 2.2) > 2.1 - 1.4 * np.clip(1 - z / 60, 0, 1)) * np.clip(1 - z / 62, 0, 1); c = mix(c, (.040, .027, .016), np.clip(up ** 1.4 * .85 + .5 * ND.gaussian_filter(drops.astype('f4'), .8), 0, .9))
        c = c * (1 - .16 * np.clip((z - 128) / 26, 0, 1) * np.clip((186 - z) / 30, 0, 1))[..., None]                 # damp under the eave
    else: c = mix(c, (.052, .041, .020), np.clip(.18 + .13 * noise(120, 9) + .10 * noise(30, 26), 0, .5))                # soot and algae in the run of the water
    gy, gx = (np.roll(h, -1, a) - np.roll(h, 1, a) for a in (0, 1)); nr = np.dstack([-gx, gy, np.full_like(h, 4.0)]); nr /= np.linalg.norm(nr, axis=2, keepdims=True); c = np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, 1) ** (1 / 2.4) - .055)
    b = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255).round().astype('u1')); return b(c), b(nr * .5 + .5)


def hangar_canvas(smd, vmdl):
    """{file: text or picture} of the hangar's new outside: smd and vmdl are the texts of the live hangar_lod0.smd and hangar.vmdl"""
    s, n = hangar_canvas_smd(smd); E = '\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s.vmat"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n'; old = E % ('stock_canvas', 'materials/models/tw/stock/canvas.vmat'); new = ''.join(E % ('hangar_' + k, HC + k + '.vmat') for k in ('roof', 'wall'))
    if new not in vmdl: assert vmdl.count(old) == 1, 'hangar.vmdl: the canvas remap was not found'; vmdl = vmdl.replace(old, new)
    out = {'models/tw/hangar/hangar_lod0.smd': s, 'models/tw/hangar/hangar.vmdl': vmdl}
    for k in ('wall', 'roof'):
        c, nm = hangar_canvas_tex(k == 'roof'); out[HC + k + '_color.png'] = c; out[HC + k + '_normal.png'] = nm
        out[HC + k + '.vmat'] = '// weathered canvas, outside of the hangar (%s): tools/p_misc.py hangar_canvas\n\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\tF_SPECULAR 1\n\tTextureColor "%s_color.png"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tg_flMetalness "0.000"\n\tTextureRoughness "[0.950000 0.950000 0.950000 0.000000]"\n\tTextureNormal "%s_normal.png"\n}\n' % (k, HC + k, HC + k)
    return out, n


def specs():
    W = lambda c: S.wood(c, mud_top=3, wet=0.3)
    rope = lambda c: S.canvas(c, base=S._c(0.55, 0.47, 0.33), mud_top=0)
    out = {}
    sh = {'wood': W, 'rope': rope}
    for name, (L, Wd, H, txt) in {'crate_shells': (30, 16, 12, ['18 PDR', 'H.E. 4']), 'crate_long': (44, 18, 14, ['S.A.A.', '1000 RDS']),
                                  'crate_german': (36, 20, 14, ['7,7 cm', 'F.K. Gr.'])}.items():
        m0, tops = crate(L, Wd, H, seed=hash(name) % 997)
        m1, _ = crate(L, Wd, H, seed=hash(name) % 997, lod=1)
        img = text_img(txt, 512, 192, color=(0.08, 0.07, 0.06), font=FONT)
        for mm in (m0, m1):
            mm.add(geo.decal(0, (-L * 0.4, -Wd * 0.4, H + 0.6), (1, 0, 0), (0, 1, 0), (L * 0.8, Wd * 0.8), lift=0.16))
        out[name] = dict(lods=[m0, m1], size=512, ground=0.0, shaders={'wood': W, 'rope': rope}, surface='wood', decal_imgs=[img],
                         stock={'wood': 'boards', 'rope': 'rope'},
                         hulls=[np.array([[x, y, z] for x in (-L / 2, L / 2) for y in (-Wd / 2, Wd / 2) for z in (0, H + 0.6)])], res=0.5)
    bst = {'brass': 'brass', 'proj': 'paint_khaki'}
    bsh = {'brass': S.brass, 'proj': lambda c: S.painted_steel(c, S._c(0.32, 0.34, 0.28), chip=0.3, mud_top=2, edge_k=0.2)}
    bsh.update(copper=lambda c: dict(S.brass(c), color=S.brass(c)['color'] * np.array([1.0, 0.62, 0.55], np.float32)),
               wicker=wicker, rope=lambda c: S.canvas(c, base=S._c(0.55, 0.47, 0.33), mud_top=0), wood=W,
               hole=lambda c: dict(color=np.tile(S._c(0.03, 0.025, 0.02), (c.n, 1)), rough=np.full(c.n, 0.9, np.float32),
                                   metal=np.zeros(c.n, np.float32), height=np.zeros(c.n, np.float32)))
    out['shell_pile'] = dict(lods=[shell_pile(1), shell_pile(1, 1)], size=1024, ground=0.0, metal=True, shaders=bsh, stock=bst, surface='metal',
                             hulls=[np.array([[x, y, z] for x in (-12, 12) for y in (-11, 6) for z in (0, 11)])], res=0.4)
    out['casings'] = dict(lods=[casings(2), casings(2, 1)], size=512, ground=0.0, metal=True, shaders=bsh, stock=bst, surface='metal', hulls=[], res=0.4)
    hsh = {'helmet': lambda c: S.painted_steel(c, S._c(0.30, 0.31, 0.22), chip=0.3, mud_top=2, edge_k=0.15)}
    out['helmet_brodie'] = dict(lods=[helmet('brodie', 1)], size=256, ground=0.0, metal=True, shaders=hsh, stock={'helmet': 'paint_khaki'}, surface='metal', hulls=[], res=0.25)
    hsh2 = {'helmet': lambda c: S.painted_steel(c, S._c(0.36, 0.38, 0.33), chip=0.3, mud_top=2, edge_k=0.15)}
    out['helmet_stahl'] = dict(lods=[helmet('stahl', 2)], size=256, ground=0.0, metal=True, shaders=hsh2, stock={'helmet': 'paint_feld'}, surface='metal', hulls=[], res=0.25)
    ssh = {'wood': W, 'canvas': lambda c: S.canvas(c, mud_top=2), 'gunsteel': lambda c: S.rust_steel(c, mud_top=1)}
    out['stretcher'] = dict(lods=[stretcher(3)], size=512, ground=0.0, metal=True, shaders=ssh, stock={'wood': 'boards', 'canvas': 'canvas', 'gunsteel': 'rust_fine'}, surface='cloth',
                            hulls=[np.array([[x, y, z] for x in (-46, 46) for y in (-12, 12) for z in (0, 6)])], res=0.5)
    # red-cross crate
    m0, tops = crate(30, 20, 18, seed=41); m1, _ = crate(30, 20, 18, seed=41, lod=1)
    rc = cross_img()
    for mm in (m0, m1):
        mm.add(geo.decal(0, (-9, -9, 18.6), (1, 0, 0), (0, 1, 0), (18, 18), lift=0.16))
        mm.add(geo.decal(0, (-7, -10.0, 2), (1, 0, 0), (0, 0, 1), (14, 14), lift=0.14))
    medic = lambda c: S.decal_proj(S.decal_proj(c, rc, W, (-9, -9, 18), (1, 0, 0), (0, 1, 0), (18, 18), facing=(0, 0, 1)), rc, None, (-7, -10.5, 2), (1, 0, 0), (0, 0, 1), (14, 14), facing=(0, -1, 0)) if False else S.decal_proj(c, rc, lambda cc: S.decal_proj(cc, rc, W, (-7, -10.5, 2), (1, 0, 0), (0, 0, 1), (14, 14), facing=(0, -1, 0)), (-9, -9, 18), (1, 0, 0), (0, 1, 0), (18, 18), facing=(0, 0, 1))
    out['crate_medical'] = dict(lods=[m0, m1], size=512, ground=0.0, shaders={'wood': W, 'rope': rope}, decal_imgs=[rc], stock={'wood': 'boards', 'rope': 'rope'},
                                surface='wood', hulls=[np.array([[x, y, z] for x in (-15, 15) for y in (-10, 10) for z in (0, 18.6)])], res=0.5)
    signs = {'sign_dressing_gb': ['DRESSING', 'STATION'], 'sign_dressing_de': ['VERBAND-', 'PLATZ'], 'sign_mortars_gb': ['TRENCH', 'MORTARS'],
             'sign_mortars_de': ['MINEN-', 'WERFER'], 'sign_firetrench_gb': ['FIRE', 'TRENCH'], 'sign_firetrench_de': ['FEUER-', 'GRABEN'],
             'sign_piccadilly': ['PICCADILLY', 'CIRCUS'], 'sign_unter_den_linden': ['UNTER DEN', 'LINDEN'], 'sign_danger': ['DANGER', 'SNIPERS'],
             'sign_achtung': ['ACHTUNG!', 'FEIND SIEHT'], 'sign_airfield_gb': ['R.F.C.', 'AERODROME'], 'sign_airfield_de': ['JAGD-', 'STAFFEL'],
             'sign_wood_gb': ['TO THE', 'WOOD'], 'sign_wood_de': ['ZUM', 'WALD'],
             'sign_sap_gb': ['SAP 7', 'NO NAKED LIGHTS'], 'sign_sap_de': ['STOLLEN 7', 'RUHE!']}
    for k, (name, lines) in enumerate(signs.items()):
        m0, ch = sign(lines, seed=60 + k)
        img = text_img(lines, 512, 160, color=(0.88, 0.86, 0.80) if not name.endswith('_de') and name not in ('sign_unter_den_linden', 'sign_achtung') else (0.10, 0.09, 0.08))
        base = W if not (name.endswith('_de') or name in ('sign_unter_den_linden', 'sign_achtung')) else (lambda c: S.painted_steel(c, S._c(0.78, 0.76, 0.70), chip=0.28, mud_top=4, edge_k=0.3))
        # board front face: rbox faces are +z,-z,+x,-x,+y,-y; rotated about x by 90 -> local -y face points to -y... use both big faces
        enamel = name.endswith('_de') or name in ('sign_unter_den_linden', 'sign_achtung')
        out[name] = dict(lods=[m0], size=512, ground=0.0, metal=True, shaders={'wood': W, 'board': base, 'gunsteel': lambda c: S.rust_steel(c, mud_top=0)},
                         decal_imgs=[img], stock={'wood': 'boards', 'board': 'paint_white' if enamel else 'boards', 'gunsteel': 'rust_fine'}, surface='wood', hulls=[], res=0.5)
    m0, mapc = table_station(5)
    mapimg = np.asarray(Image.open(__import__('os').path.join(__import__('os').path.dirname(__file__), 'trench_map_small.png')).convert('RGBA'), np.float32) / 255 \
        if __import__('os').path.exists(__import__('os').path.join(__import__('os').path.dirname(__file__), 'trench_map_small.png')) else text_img(['MAP'], 256, 256)
    out['plotting_table'] = dict(lods=[m0], size=1024, ground=0.0, metal=True, stock={'wood': 'boards', 'gunsteel': 'paint_dark'},
                                 shaders={'wood': W, 'gunsteel': lambda c: S.painted_steel(c, S._c(0.12, 0.12, 0.11), chip=0.2, mud_top=0),
                                          'map': lambda c: S.decal_proj(c, mapimg, lambda cc: S.canvas(cc, base=S._c(0.80, 0.76, 0.64), mud_top=0, stains=0.3), (-20, -12, 34), (1, 0, 0), (0, 1, 0), (34, 24), facing=(0, 0, 1), weather=False)},
                                 surface='wood', hulls=[np.array([[x, y, z] for x in (-24, 24) for y in (-15, 15) for z in (0, 35)])], res=0.5)
    out['ammo_box_mortar'] = dict(lods=[ammo_box(7), ammo_box(7, 1)], size=1024, ground=0.0, metal=True, stock={'wood': 'boards', 'rope': 'rope', 'bomb': 'paint_feld'},
                                  shaders={'wood': W, 'rope': rope, 'bomb': lambda c: S.painted_steel(c, S._c(0.35, 0.36, 0.30), chip=0.25, mud_top=0, edge_k=0.2)},
                                  surface='wood', hulls=[np.array([[x, y, z] for x in (-17, 17) for y in (-11, 11) for z in (0, 14)])], res=0.5)
    m0, hh = hangar(0, 8); m1, _ = hangar(1, 8)
    out['hangar'] = dict(lods=[m0, m1], lod_thresholds=[0.0, 60.0], ground=0.0, stock={'wood': 'boards', 'canvas': 'canvas', 'canvas_in': 'canvas_dark'},
                         atlases={'main': dict(size=2048), 'canvas': dict(size=2048, backfaces=False)},
                         shaders={'wood': lambda c: S.wood(c, mud_top=20, wet=0.3), 'canvas': lambda c: S.canvas(c, base=S._c(0.62, 0.58, 0.47), mud_top=24),
                                  'canvas_in': lambda c: S.canvas(c, base=S._c(0.50, 0.46, 0.37), mud_top=10)},
                         surface='cloth', hulls=hh, res=6.0)
    return out
