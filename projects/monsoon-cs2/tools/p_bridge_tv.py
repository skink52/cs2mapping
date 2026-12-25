"""The bridge and its defences rebuilt (22 Dec 2026): riveted steel truss span, river pier, concrete pillbox, road checkpoint. Names,
origins, bounds, openings and hulls are p_bridge.py's; one shared atlas (tv_bridge) for joints, signs and unique parts, own tiling
materials for the large surfaces: tv_steel (a trim sheet of painted riveted sections), tv_lace (lacing bars, cut-out), tv_plank (sawn deck
boards), tv_concrete (board-marked concrete, its picture tied to the wall's height), tv_ashlar (coursed river masonry with its tide line),
tv_screed (struck-off slab tops, laid bay by bay), tv_broken (gravel and mortar where concrete broke). Bullet strikes, chips and craters are cut
into the models, never painted into a tile. The checkpoint's sandbags are the old model's, bag for bag.
Real pieces they follow: a colonial Warren through-truss of the 1900s-1930s (members built of channels tied by lacing bars, gusset plates
riveted hot, plate-girder floor beams, hardwood deck with running boards), a masonry pier with cutwaters and a cast bearing shelf, a
1951 De Lattre line blockhouse, a road post of the 1960s. AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
from scipy import ndimage, signal
import geo, mv_geo as MG, tv_kit as K, tv_shade as H
from tv_kit import named, bevel_box, pole, frame, rot, euler
from noise import fbm, ridged, cells, hash01, smoothstep as ss

c3, mix = H.c3, H.mix
PAINT, PAINT_LT, PAINT_DK = c3(0.290, 0.298, 0.255), c3(0.392, 0.390, 0.332), c3(0.190, 0.195, 0.162)     # grey-green bridge paint, chalked, in the wet
LEAD = c3(0.290, 0.185, 0.135); RUST, RUST_LT, RUST_DK = c3(0.235, 0.152, 0.105), c3(0.330, 0.228, 0.155), c3(0.130, 0.092, 0.073)


# ---------------------------------------------------------------- tiling materials
def tn(w, h, fu, fv, o, seed, gain=0.5):
    """periodic value noise w x h px, fu x fv cells at the first octave, mean 0, deviation 1"""
    r = np.random.RandomState(seed); s = np.zeros((h, w), np.float32); a = 1.0
    for k in range(o):
        gu, gv = max(1, int(fu * 2 ** k)), max(1, int(fv * 2 ** k))
        if gu > w or gv > h: break
        s += a * ndimage.zoom(r.rand(gv, gu).astype(np.float32), (h / gv, w / gu), order=1 if gu * gv > 60000 else 3, mode='grid-wrap', grid_mode=True)[:h, :w]; a *= gain
    s -= s.mean(); return s / (s.std() + 1e-9)


def run_down(src, axis, L):
    """what a source leaves behind downstream along the axis: exponential tail of length L px (wraps)"""
    a = np.exp(-1.0 / L); s = np.concatenate([src, src], axis); s = signal.lfilter([1 - a], [1, -a], s, axis=axis); n = src.shape[axis]; return np.take(s, np.arange(n, 2 * n), axis).astype(np.float32)


# tv_steel: 100 u along x 100 u down, 20.5 px a unit. band -> (top, height) in units; x runs along the member
SB = dict(chord=(0, 16), cover=(16, 11), web=(27, 9), flange=(36, 4), angle=(40, 4), laced=(44, 8), girder=(52, 16), stringer=(68, 10), under=(78, 9), plate=(87, 12.6))


def steel_sheet(Z=2048, S=100.0):
    d = Z / S; y, x = (np.mgrid[0:Z, 0:Z].astype(np.float32) + 0.5) / d; h = np.zeros((Z, Z), np.float32); src = np.zeros_like(h); run = np.zeros_like(h); wet = np.zeros_like(h); dark = np.zeros_like(h); r_ = np.random.RandomState(4)
    n1, n2, n3, n4 = tn(Z, Z, 5, 5, 5, 1), tn(Z, Z, 26, 26, 4, 2), tn(Z, Z, 160, 160, 3, 3), tn(Z, Z, 11, 11, 5, 6)
    W = lambda b: slice(int(SB[b][0] * d), int((SB[b][0] + SB[b][1]) * d))
    def rivets(b, yy, pitch, r=0.72, x0=0.0, miss=()):
        """a row of snap-head rivets at yy under the band's top"""
        Y = SB[b][0] + yy; w = slice(max(0, int((Y - 2) * d)), int((Y + 2) * d)); u = (x[w] - x0) / pitch; i = np.round(u); q = np.hypot((u - i) * pitch, y[w] - Y); i = i.astype(int) % int(round(S / pitch)); ok = ~np.isin(i, miss); rr = r * (0.94 + 0.1 * hash01(i, 3))
        dome = np.sqrt(np.clip(1 - (q / rr) ** 2, 0, 1)) * 0.46 * ok; h[w] = np.maximum(h[w], h[w] * (q > rr) + (h[w] + dome) * (q <= rr)); src[w] += np.clip(1 - np.abs(q - rr) / 0.42, 0, 1) * (0.35 + 0.9 * hash01(i, 5 + int(yy))) * ok; dark[w] = np.maximum(dark[w], np.clip(1 - (q - rr) / 0.35, 0, 1) * (q > rr) * 0.6 * ok)
        src[w] += (q < 0.5) * (~ok) * 2.0
    def step(b, y0, y1, z):
        """a plate or angle leg riveted on: its edge holds water"""
        a = SB[b][0]; w = W(b); yy = y[w] - a; m = (yy > y0) & (yy < y1); h[w] += z * m
        for e, sg in ((y0, -1), (y1, 1)):
            if e <= 0.05 or e >= SB[b][1] - 0.05: continue
            t = (yy - e) * sg; src[w] += np.clip(1 - np.abs(t - 0.10) / 0.22, 0, 1) * 0.85; dark[w] = np.maximum(dark[w], np.clip(1 - np.abs(t - 0.08) / 0.16, 0, 1) * 0.8)
    step('chord', 0, 3.6, 0.45); step('chord', 12.4, 16, 0.45); rivets('chord', 1.9, 5.0); rivets('chord', 14.1, 5.0); run[W('chord')] = 1; wet[W('chord')] = np.linspace(0, 0.5, W('chord').stop - W('chord').start)[:, None]
    for q in (25.0, 75.0):                                                  # butt splice of the web: a cover strap with two rows
        w = W('chord'); m = np.abs(x[w] - q) < 5.2; m &= (y[w] > 3.8) & (y[w] < 12.2); h[w] += 0.4 * m; e = np.abs(np.abs(x[w] - q) - 5.25); src[w] += np.clip(1 - e / 0.25, 0, 1) * ((y[w] > 3.8) & (y[w] < 12.2)) * 0.8; dark[w] = np.maximum(dark[w], np.clip(1 - e / 0.16, 0, 1) * ((y[w] > 3.8) & (y[w] < 12.2)) * 0.7)
        for ox in (-3.6, -1.4, 1.4, 3.6):
            for oy in (5.4, 8.0, 10.6): Q = np.hypot(x[w] - q - ox, y[w] - oy); h[w] += np.sqrt(np.clip(1 - (Q / 0.7) ** 2, 0, 1)) * 0.45; src[w] += np.clip(1 - np.abs(Q - 0.7) / 0.4, 0, 1) * r_.uniform(0.3, 1.0)
    rivets('cover', 1.9, 5.0); rivets('cover', 9.1, 5.0); wet[W('cover')] = 0.35
    rivets('web', 1.15, 10.0, 0.66); rivets('web', 7.85, 10.0, 0.66, 5.0); run[W('web')] = 2; rivets('flange', 1.7, 5.0, 0.62); run[W('flange')] = 2; rivets('angle', 2.1, 50.0, 0.75, 12.0); step('angle', 3.35, 4.0, 0.2)
    b = SB['laced'][0]; w = W('laced'); yy = y[w] - b; xx = x[w] % 10.0; lb = [np.abs((xx - 10 * yy / 8 * sg - (0 if sg > 0 else 10) + 5) % 10 - 5) * 0.62 for sg in (1, -1)]      # opaque lacing for the far LODs
    bar = np.minimum(lb[0], lb[1]) < 0.95; edge = (yy < 1.1) | (yy > 6.9); h[w] += 0.35 * (bar | edge); dark[w] = np.where(bar | edge, dark[w], 0.93); run[w] = 2
    step('girder', 0, 3.4, 0.4); step('girder', 12.6, 16, 0.4); rivets('girder', 1.8, 5.0); rivets('girder', 14.3, 5.0); run[W('girder')] = 1; wet[W('girder')] = np.linspace(0.25, 1.0, W('girder').stop - W('girder').start)[:, None]
    step('stringer', 0, 2.2, 0.3); step('stringer', 7.8, 10, 0.3); rivets('stringer', 1.2, 6.25, 0.6); rivets('stringer', 8.9, 6.25, 0.6); run[W('stringer')] = 1; wet[W('stringer')] = np.linspace(0.2, 0.8, W('stringer').stop - W('stringer').start)[:, None]
    rivets('under', 1.8, 5.0); rivets('under', 7.2, 5.0); wet[W('under')] = 0.75
    # rust: starts at heads, seams and scratches, then follows the water
    k = np.clip(0.55 + 0.75 * n4, 0, 1.6); s = src * k; brk = np.clip(0.5 + 0.8 * tn(Z, Z, 220, 12, 3, 7), 0, 2); brk2 = np.clip(0.5 + 0.8 * tn(Z, Z, 12, 220, 3, 8), 0, 2)
    tail = np.where(run == 1, run_down(s, 0, 2.6 * d) * brk, np.where(run == 2, run_down(s, 1, 3.4 * d) * brk2, ndimage.gaussian_filter(s, 0.5 * d, mode='wrap') * 0.8))
    patch = ss(0.75, 1.9, 0.55 * n1 + 0.75 * n4 + 0.45 * n2 + 0.95 * wet) * np.clip(0.75 + 0.35 * n2, 0.2, 1); R = np.clip(0.85 * s + 1.9 * tail + patch + 0.18 * n3 * (patch > 0.02), 0, 2)
    scab = ss(0.42, 0.58, R + 0.14 * n2 + 0.05 * n3); lead = ss(0.30, 0.40, R + 0.14 * n2 + 0.05 * n3) * (1 - scab); stain = np.clip(R * 1.2, 0, 1)
    c = mix(PAINT, PAINT_LT, np.clip(0.42 + 0.26 * n1 + 0.10 * n2, 0, 1)); c = mix(c, PAINT_DK, np.clip(0.30 * wet + 0.16 * (tn(Z, Z, 60, 4, 4, 9) > 0.9), 0, 1)); c = c * (0.98 + 0.03 * n3)[..., None]
    c = mix(c, c3(0.33, 0.26, 0.185), stain * 0.55); c = mix(c, LEAD, lead * 0.65); rc = mix(RUST, RUST_LT, np.clip(0.35 + 0.35 * n2 + 0.22 * n3, 0, 1)); rc = mix(rc, RUST_DK, np.clip(0.35 * n4 + 0.35 * patch + 0.2, 0, 1) * 0.75); c = mix(c, rc, scab)
    chip = ss(1.75, 2.1, n2 + 0.7 * n3) * (1 - scab); c = mix(c, RUST_DK * 1.2, chip * 0.8); dust = ss(0.3, 1.6, tn(Z, Z, 7, 7, 4, 10)) * np.isin(run, (0,)); c = mix(c, H.DUST * 0.85, dust * 0.30)
    c = c * (1 - 0.72 * dark)[..., None]; bl = ndimage.gaussian_filter(h, 0.35 * d, mode='wrap'); ao = np.clip(1 - 0.9 * np.clip(bl - h, 0, 1) - 0.7 * dark, 0.15, 1); up = np.clip(h - bl, 0, 1); c = mix(c, c * 1.35 + 0.02, np.clip(up * 1.3, 0, 0.6))
    hh = h + 0.035 * scab * (0.5 + 0.6 * n3) - 0.02 * lead - 0.02 * chip + 0.006 * n3
    return dict(color=np.clip(c, 0, 1), rough=np.clip(0.56 + 0.06 * n2 + 0.30 * scab + 0.12 * stain, 0.3, 1), height=ndimage.gaussian_filter(hh, 0.7, mode='wrap'), ao=ao, d=d, strength=1.0)


def lace_sheet(w=1024, h=256):
    """double lacing, 40 u along x 10 u across: flat bars 1.9 u wide riveted where they cross and to the angle legs at both edges"""
    d = w / 40.0; y, x = (np.mgrid[0:h, 0:w].astype(np.float32) + 0.5) / d; Z = np.zeros((h, w), np.float32); on = np.zeros((h, w), bool); src = np.zeros_like(Z); P = 10.0; ca = np.cos(np.arctan2(10.0, 7.6))
    for sg, z in ((1, 0.30), (-1, 0.62)):
        t = (x - sg * (y - 1.2) * P / 7.6 + P / 2) % P - P / 2; q = np.abs(t) * np.sin(np.arctan2(7.6, P)); m = q < 1.0; Z = np.where(m, np.maximum(Z, z + 0.08 * np.clip((1.0 - q) * 6, 0, 1)), Z); src += np.clip(1 - np.abs(q - 1.0) / 0.25, 0, 1) * 0.35; on |= m
    e = (y < 1.45) | (y > 8.55); Z = np.where(e, np.maximum(Z, 0.75), Z); on |= e; src += np.clip(1 - np.abs(np.minimum(np.abs(y - 1.45), np.abs(y - 8.55))) / 0.25, 0, 1) * 0.8
    for yy in (0.95, 9.05, 5.0):
        for x0 in ((0.0,) if yy != 5.0 else (5.0,)): q = np.hypot((x - x0 + 5) % 10 - 5, y - yy); Z += 0.42 * np.sqrt(np.clip(1 - (q / 0.62) ** 2, 0, 1)); src += np.clip(1 - np.abs(q - 0.62) / 0.4, 0, 1)
    n1, n2, n3 = tn(w, h, 6, 2, 4, 21), tn(w, h, 24, 6, 4, 22), tn(w, h, 140, 36, 3, 23); R = src * np.clip(0.55 + 0.5 * n1, 0, 1.5) + ss(0.4, 1.5, n1 + 0.5 * n2); scab = ss(0.45, 0.62, R + 0.14 * n2); c = mix(PAINT, PAINT_LT, np.clip(0.4 + 0.25 * n1 + 0.1 * n2, 0, 1)); c = mix(c, c3(0.33, 0.26, 0.185), np.clip(R, 0, 1) * 0.5); c = mix(c, mix(mix(RUST, RUST_LT, np.clip(0.25 + 0.3 * n2 + 0.2 * n3, 0, 1)), RUST_DK, np.clip(0.35 + 0.35 * n1, 0, 1) * 0.75), scab)
    sh = ndimage.gaussian_filter(Z, 0.35 * d, mode='wrap'); ao = np.clip(1 - 0.9 * np.clip(sh - Z, 0, 1), 0.3, 1); c = np.where(on[..., None], c, ndimage.gaussian_filter(c, (4, 4, 0))) * (0.55 + 0.45 * ao)[..., None]
    return dict(color=np.clip(c, 0, 1), rough=np.clip(0.6 + 0.28 * scab, 0, 1), height=ndimage.gaussian_filter(Z, 0.7) + 0.02 * n3 * scab, ao=ao, alpha=on.astype(np.float32), d=d, strength=0.9)


NB, BW = 5, 80.0 / 6          # tv_plank: boards in the sheet, width of one; the sixth strip is end grain


def plank_sheet(w=2048, h=1024):
    """160 u along x 80 u: five hardwood deck boards, spiked where the stringers run (every 30 u from the middle), and a strip of end grain"""
    d = w / 160.0; y, x = (np.mgrid[0:h, 0:w].astype(np.float32) + 0.5) / d; k = np.minimum((y / BW).astype(int), 5); v = y - k * BW; r = np.random.RandomState(31); C = np.zeros((h, w, 3), np.float32); Hh = np.zeros((h, w), np.float32); ro = np.zeros((h, w), np.float32)
    n1, n2, n3 = tn(w, h, 4, 6, 4, 32), tn(w, h, 24, 24, 4, 33), tn(w, h, 300, 150, 2, 34); fib = tn(w, h, 10, 420, 2, 35); fl = tn(w, h, 5, 60, 4, 36)
    for i in range(NB):
        s = slice(int(round(i * BW * d)), int(round((i + 1) * BW * d))); X, Y = x[s], v[s]; off = r.uniform(-9, 9); bow = r.uniform(-2.2, 2.2); Yk = Y - BW / 2 - off + bow * np.sin(X / 160 * 2 * np.pi + r.uniform(0, 6)); kn = np.zeros_like(X); pull = 0
        for j in range(r.randint(1, 4)):                                       # knots: the grain flows round them
            kx, ky, kr = r.uniform(8, 152), r.uniform(2.5, BW - 2.5), r.uniform(0.5, 1.1); dx, dy = X - kx, Y - ky; q = np.hypot(dx * 0.62, dy) / kr; kn = np.maximum(kn, np.clip(1.25 - q, 0, 1)); pull = pull + dy * np.exp(-(dx / (kr * 4.5)) ** 2 - (dy / (kr * 2.6)) ** 2) * -0.75
        g = (Yk + pull + 0.55 * fl[s]) * 1.35; ring = g % 1.0; late = ss(0.35, 0.9, ring) * (1 - ss(0.9, 1.0, ring)) * np.clip(0.75 + 0.35 * n2[s], 0.2, 1.2); t = r.uniform(-1, 1)
        wear = np.clip(1 - np.abs(Y - BW / 2) / (BW / 2), 0, 1) ** 0.6; a = np.clip(0.62 + 0.22 * t + 0.20 * n1[s] + 0.10 * n2[s], 0, 1); c = mix(c3(0.400, 0.320, 0.238), c3(0.490, 0.460, 0.405), np.clip(a + 0.10, 0, 1)) * (0.89 + 0.11 * t); c = c * (1 - 0.26 * late)[..., None] * (1 + 0.075 * fib[s])[..., None]
        ck = ss(1.45, 2.3, fl[s] * 0.8 + tn(w, h, 3, 90, 3, 40 + i)[s]) * np.clip(1.15 - 0.55 * wear, 0, 1); c = mix(c, c3(0.075, 0.06, 0.048), ck * 0.85); c = mix(c, c3(0.17, 0.115, 0.075), np.clip(kn, 0, 1) * 0.85)
        dirt = ss(0.2, 1.7, n1[s] + 0.6 * n2[s]); c = mix(c, H.MUD * 1.15, dirt * 0.42); oil = ss(1.3, 2.2, tn(w, h, 6, 5, 4, 50 + i)[s]); c = mix(c, c3(0.085, 0.075, 0.062), oil * 0.55)
        e = np.minimum(Y, BW - Y) + 0.18 * n2[s]; arr = ss(0.75, 0.10, e); c = mix(c, c * 0.42, arr * 0.75); z = 0.10 * wear - 0.42 * arr - 0.085 * late * (1 - 0.3 * wear) - 0.22 * ck + 0.018 * fib[s] + 0.10 * np.clip(kn, 0, 1)
        for px in range(20, 160, 30):                                           # two spikes a bearer, sunk a little, bleeding rust along the grain
            for py in (2.9, BW - 2.9):
                qx, qy = px + r.uniform(-0.7, 0.7), py + r.uniform(-0.5, 0.5); q = np.maximum(np.abs(X - qx), np.abs(Y - qy)); hd = q < 0.55; dent = np.exp(-(np.hypot(X - qx, Y - qy) / 1.15) ** 2); st = np.exp(-(np.abs(X - qx) / r.uniform(1.6, 4.5)) - ((Y - qy) / 0.8) ** 2); c = mix(c, c3(0.105, 0.075, 0.055), np.clip(st * 0.75, 0, 1)); c = np.where(hd[..., None], mix(RUST_DK * 1.25, RUST, np.clip(0.5 + 0.4 * n3[s], 0, 1)), c); z = np.where(hd, -0.05, z - 0.20 * dent)
        C[s] = c * (0.97 + 0.03 * n3[s])[..., None]; Hh[s] = z; ro[s] = 0.84 + 0.04 * fib[s] - 0.10 * wear - 0.25 * oil
    s = slice(int(round(NB * BW * d)), h); X, Y = x[s], v[s]; i = np.floor(X / 16.0).astype(int); u = X % 16.0; cx, cy = hash01(i, 1) * 16, hash01(i, 2) * 26 - 6; q = np.hypot(u - cx, Y - cy) + 0.35 * fl[s]; rg = (q * 1.3) % 1.0; a = np.arctan2(Y - cy, u - cx); ck = ss(0.975, 0.997, np.abs(np.sin(a * 4.5 + 0.25 * fl[s] + hash01(i, 3) * 6))) * ss(1.5, 5, q)
    c = mix(c3(0.29, 0.215, 0.145), c3(0.175, 0.135, 0.095), 0.6 * ss(0.3, 0.9, rg) + 0.15 * n2[s] + 0.2); C[s] = mix(c, c3(0.06, 0.05, 0.04), ck * 0.8); Hh[s] = -0.06 * rg - 0.2 * ck; ro[s] = 0.92
    bl = ndimage.gaussian_filter(Hh, 5, mode='wrap'); ao = np.clip(1 - 1.5 * np.clip(bl - Hh, 0, 1), 0.35, 1)
    return dict(color=np.clip(C * (0.6 + 0.4 * ao)[..., None], 0, 1), rough=np.clip(ro, 0.35, 1), height=ndimage.gaussian_filter(Hh, 0.6, mode='wrap'), ao=ao, d=d, strength=1.0)


def conc_field(w, h, d, x, y, seed, board=8.25, joint=1.0):
    """fair cast concrete off a rough board shutter: -> colour, height, fine noise. y runs down, boards lie level"""
    r = np.random.RandomState(seed); j = np.floor(y / board).astype(int); v = y - j * board; nb = j.max() + 1; off = r.uniform(0, 90, nb)[j]; ln = np.floor((x + off) / 100.0).astype(int) % 2; ue = np.minimum((x + off) % 100.0, 100 - (x + off) % 100.0); t = r.rand(nb * 2)[(j * 2 + ln) % (nb * 2)]; o = r.uniform(-1, 1, nb * 2)[(j * 2 + ln + 3) % (nb * 2)]
    n1, n2, n3 = tn(w, h, 5, 5, 5, seed + 1), tn(w, h, 30, 30, 4, seed + 2), tn(w, h, 260, 260, 2, seed + 3); gr = tn(w, h, 7, 200, 3, seed + 4); g = np.sin(v * 5.2 + 1.6 * tn(w, h, 6, 26, 3, seed + 5) + t * 40)
    e = np.minimum(np.minimum(v, board - v) + 0.10 * n2, ue + 0.05 * n2); fin = ss(0.34, 0.06, e) * joint; hole = ss(1.75, 2.3, tn(w, h, 420, 420, 2, seed + 6)) * ss(-0.4, 1.2, n2)
    z = 0.13 * o + 0.020 * g * np.clip(0.5 + 0.7 * n1, 0, 1.6) + 0.030 * gr + 0.16 * fin * (0.5 + 0.7 * ss(-0.5, 1, n2)) - 0.14 * hole + 0.05 * n2 + 0.012 * n3
    c = mix(c3(0.475, 0.462, 0.415), c3(0.395, 0.388, 0.352), np.clip(0.45 + 0.30 * n1 + 0.8 * (t - 0.5), 0, 1)) * (0.97 + 0.022 * n3 + 0.02 * gr)[..., None]; c = mix(c, c3(0.52, 0.505, 0.455), ss(0.6, 1.9, n2) * 0.35); c = c * (1 - 0.22 * fin - 0.45 * hole)[..., None]
    return c, z, n1, n2, n3


def concrete_sheet(Z=2048, S=200.0):
    """200 u x 200 u. v 0..99: a wall outside, from under the roof slab (v 0 = z 98) to the ground: drips, algae, splashed laterite, strikes;
    v 99..200: the same wall inside: lime wash, lamp soot"""
    d = Z / S; y, x = (np.mgrid[0:Z, 0:Z].astype(np.float32) + 0.5) / d; c, z, n1, n2, n3 = conc_field(Z, Z, d, x, y, 60); r = np.random.RandomState(61); ex = y < 99; iy = y - 99.0; inn = y >= 99; ro = 0.86 + 0.03 * n3
    for q in (24.7, 57.7):                                                     # pour joints: a day's lift, honeycombed under the line
        dd = y - q - 0.35 * n2 - 0.5 * tn(Z, Z, 6, 1, 3, 62); l = np.exp(-(dd / 0.28) ** 2); hc = ss(0.5, 1.6, tn(Z, Z, 90, 90, 3, 63) + 0.6 * n1) * np.exp(-np.clip(dd, 0, 9) / 2.2) * (dd > 0); z = z - 0.18 * l - 0.35 * hc; c = c * (1 - 0.40 * l - 0.45 * hc)[..., None]
        for xx in np.arange(12.5, 200, 25.0):                                  # form ties, their wire rusting
            for zone in (0, 99): hx, hy = xx + r.uniform(-1, 1), q - 12 + zone + r.uniform(-.5, .5); Q = np.hypot(x - hx, y - hy); z = z - 0.45 * ss(0.62, 0.45, Q); c = mix(c, c3(0.12, 0.10, 0.085), ss(0.66, 0.5, Q)); L = r.uniform(3, 16) if zone == 0 else 2; dn = y - hy; c = mix(c, c3(0.34, 0.225, 0.14), np.where(dn > 0, np.exp(-dn / L), 0) * np.exp(-((x - hx + 0.12 * n2) / 0.55) ** 2) * 0.42)
    # water outside: black algae from the eave, lime runs, green foot, laterite splash
    w1 = ss(0.0, 1.7, tn(Z, 64, 34, 1, 5, 64)[:1] + 0.55 * tn(Z, 64, 7, 1, 3, 65)[:1]); reach = 8 + 62 * w1; f = ss(1.0, 0.0, y / reach) * w1 * ex; brk = np.clip(0.72 + 0.32 * tn(Z, Z, 150, 6, 4, 66) + 0.15 * n2, 0, 1); alg = np.clip(f * brk * 1.25 + ss(4.5, 0.0, y + 1.2 * n2) * 0.65 * ex, 0, 1); c = mix(c, c * 0.40 + c3(0.020, 0.021, 0.014), alg * 0.80)
    w2 = ss(1.15, 1.9, tn(Z, 64, 30, 1, 3, 67)[:1]); c = mix(c, c3(0.62, 0.60, 0.54), ss(1, 0, np.abs(y - 25) / 26) * (y > 24.7) * w2 * np.clip(0.6 + 0.4 * n2, 0, 1) * 0.40 * ex)
    ft = np.clip(1.15 - (98 - y) / (7.5 + 3.5 * tn(Z, 64, 9, 1, 4, 68)[:1].clip(-1.6, 2)) + 0.13 * n2, 0, 1) * ex; c = mix(c, c3(0.315, 0.245, 0.175) * (0.95 + 0.05 * n3)[..., None], ft * 0.80); gm = ss(0.1, 1.2, n1 + 0.5 * n2) * np.clip(1.25 - (98 - y) / 26, 0, 1) * ex; c = mix(c, c3(0.215, 0.215, 0.145), gm * 0.55); mo = ss(0.55, 1.6, n1 * 0.6 + n2 * 0.6 + 0.35 * n3) * np.clip(alg * 1.0 + gm * 0.6, 0, 1); c = mix(c, c3(0.165, 0.170, 0.108) * (0.9 + 0.12 * n3)[..., None], mo * 0.62 * ex); z = z + 0.10 * mo * (0.6 + 0.5 * n3) * ex; ro = ro + 0.05 * mo - 0.10 * alg
    # inside: lime wash gone in scales, soot over the lamp and the slits, hands and backs along the wall
    lw = ss(0.35, 0.05, 0.55 * n1 + 0.40 * n2 - 0.30 + 0.9 * np.clip((iy - 72) / 26, 0, 1)) * inn; c = mix(c, c3(0.565, 0.545, 0.475) * (0.98 + 0.025 * n2)[..., None], lw * 0.85); z = z + 0.045 * lw; so = ss(0.0, 1.6, tn(Z, 64, 5, 1, 4, 69)[:1]) * np.exp(-np.clip(iy, 0, 99) / 17) * inn; c = mix(c, c * 0.33, np.clip(so * (0.8 + 0.2 * n2), 0, 1) * 0.8); c = mix(c, c3(0.285, 0.23, 0.17), np.clip(1.1 - (95 - iy) / 13 + 0.15 * n2, 0, 1) * 0.6 * inn); c = mix(c, c * 0.72, np.exp(-((iy - 52) / 9) ** 2) * ss(-0.4, 1.2, n1) * inn * 0.6)
    # cracks: from the slits outwards
    from PIL import Image, ImageDraw
    im = Image.new('L', (Z, Z), 0); dr = ImageDraw.Draw(im)
    for i in range(15):                                                    # each starts at a joint or a tie hole and works its way across, forking once or twice
        X, Y, a = r.uniform(0, 200), r.choice([24.7, 57.7, 24.7 + 99, 57.7 + 99, 90, 188]), r.choice([-1, 1]) * r.uniform(1.0, 1.9); todo = [(X, Y, a, r.uniform(10, 34))]
        while todo:
            X, Y, a, L = todo.pop(); hd = a; q = [(X, Y)]
            while L > 0 and 1 < Y < 193 and (abs(Y - 99) > 2):
                l = r.uniform(0.5, 2.2); hd = 0.72 * hd + 0.28 * a + r.normal(0, 0.30); X += l * np.cos(hd); Y += l * np.sin(hd); L -= l; q.append((X, Y))
                if r.rand() < 0.035 and L > 5: todo.append((X, Y, a + r.choice([-1, 1]) * r.uniform(0.5, 1.0), L * 0.5))
            for ox in (-200, 0, 200): dr.line([((x_ + ox) * d, y_ * d) for x_, y_ in q[:len(q) // 2 + 1]], 255, 2); dr.line([((x_ + ox) * d, y_ * d) for x_, y_ in q[len(q) // 2:]], 150, 1)
    ck = ndimage.gaussian_filter(np.asarray(im, np.float32) / 255, 0.6); c = c * (1 - 0.62 * np.clip(ck * 1.3, 0, 1) - 0.10 * np.clip(ndimage.gaussian_filter(ck, 5) * 5, 0, 1))[..., None]; z = z - 0.16 * ck
    # old dings from fragments, stones and rifle butts: shallow, ragged, each a little lighter than the wall. Bullet strikes are cut into the models (strikes()), so no burst repeats
    for i in range(46):
        X, Y, q = r.uniform(0, 200), r.uniform(3, 191), 0.22 + 0.75 * r.rand() ** 3; R_ = int(q * 2.6 * d) + 2; cx, cy = int(X * d) % Z, int(Y * d); iy_ = np.arange(cy - R_, cy + R_ + 1); ix_ = np.arange(cx - R_, cx + R_ + 1) % Z; ok = (iy_ >= 0) & (iy_ < Z); g = np.ix_(iy_[ok], ix_); dy, dx = (iy_[ok] - cy)[:, None] / d, (np.arange(-R_, R_ + 1))[None] / d; a = r.uniform(0, 3.14); e = np.hypot(dx * np.cos(a) + dy * np.sin(a), (dy * np.cos(a) - dx * np.sin(a)) * r.uniform(1.0, 1.9)) / q; an = np.arctan2(dy, dx); e = e * (1 + 0.16 * np.sin(an * 3 + X) + 0.12 * np.sin(an * 7 + Y)) + 0.14 * n2[g]; m = ss(1.08, 0.94, e); z[g] -= m * q * 0.30 * (0.7 + 0.3 * n3[g].clip(-1, 1)); c[g] = mix(c[g], c3(0.475, 0.455, 0.405) * (0.93 + 0.06 * n3[g])[..., None], m * r.uniform(0.35, 0.8))
    bl = ndimage.gaussian_filter(z, 0.8 * d, mode='wrap'); ao = np.clip(1 - 1.1 * np.clip(bl - z, 0, 1), 0.35, 1); c = c * (1 - 0.35 * np.exp(-y / 3.2) * ex - 0.35 * np.exp(-np.clip(iy, 0, 99) / 3.5) * inn)[..., None]
    return dict(color=np.clip(c * (0.75 + 0.25 * ao)[..., None], 0, 1), rough=np.clip(ro, 0.4, 1), height=ndimage.gaussian_filter(z, 0.6, mode='wrap'), ao=ao, d=d, strength=1.0)


NC, CH = 8, 14.0          # courses in the sheet, their height


def ashlar_sheet(w=2048, h=1024):
    """224 u round x 112 u down from the bearing shelf: rock-faced granite in courses, lime mortar; dry and streaked above, a flood line, the weed
    band at the river's level (38 u down), slime and silt below"""
    d = w / 224.0; y, x = (np.mgrid[0:h, 0:w].astype(np.float32) + 0.5) / d; r = np.random.RandomState(81); C = np.zeros((h, w, 3), np.float32); z = np.zeros((h, w), np.float32); n1, n2, n3 = tn(w, h, 6, 3, 5, 82), tn(w, h, 36, 18, 4, 83), tn(w, h, 260, 130, 2, 84); rk = tn(w, h, 22, 11, 5, 85, 0.6); wb = 0.22 * tn(w, h, 40, 20, 3, 86)
    tone = np.array([[0.435, 0.425, 0.385], [0.385, 0.38, 0.35], [0.475, 0.445, 0.375], [0.40, 0.375, 0.325], [0.35, 0.35, 0.33]], np.float32); mort = c3(0.42, 0.40, 0.345)
    for j in range(NC):
        s = slice(int(round(j * CH * d)), int(round((j + 1) * CH * d))); n = 8 if j % 2 else 7; e = np.cumsum(np.concatenate([[0], r.uniform(0.78, 1.22, n)])); e = e / e[-1] * 224 + (16 if j % 2 else 0); X = (x[s] - e[0]) % 224 + e[0]; i = np.clip(np.searchsorted(e, X, 'right') - 1, 0, n - 1); a, b = e[i], e[i + 1]; vy = y[s] - j * CH; ed = np.minimum(np.minimum(X - a, b - X), np.minimum(vy, CH - vy)) + wb[s]
        k = tone[r.randint(0, 5, n)] * r.uniform(0.86, 1.10, (n, 1)); ph = r.uniform(-1, 1, n)[i]; face = ss(0.45, 3.4, ed); jt = ss(0.62, 0.36, ed); zz = 0.55 * ss(0.4, 0.8, ed) + face * (0.55 + 0.42 * rk[s] + 0.35 * ph) + 0.05 * n2[s] + 0.045 * n3[s]; c = k[i] * (0.94 + 0.05 * n2[s] + 0.085 * n3[s] + 0.08 * rk[s])[..., None]; mk = r.rand(n)[i] > 0.86; zz = np.where(mk & (jt < .5), zz - 0.35 * ss(1, 3, ed), zz); C[s] = mix(c, mort * (0.92 + 0.06 * n3[s])[..., None], jt); z[s] = zz * (1 - jt) + 0.10 * jt
    lost = ss(1.0, 1.7, n1 + 0.5 * n2); jn = ss(0.25, 0.1, z); z -= 0.30 * lost * jn; C = mix(C, c3(0.13, 0.12, 0.10), lost * jn * 0.8); Y = y + 1.3 * tn(w, h, 9, 1, 4, 87) + 0.5 * n2
    w1 = ss(0.1, 1.7, tn(w, 64, 40, 1, 5, 88)[:1]); al = ss(1, 0, y / (6 + 40 * w1)) * w1 * np.clip(0.75 + 0.3 * n2, 0, 1); C = mix(C, C * 0.38, al * 0.8); lm = ss(1.2, 2.0, tn(w, 64, 36, 1, 3, 89)[:1]) * ss(30, 4, y); C = mix(C, c3(0.66, 0.64, 0.58), lm * 0.45 * np.clip(0.6 + 0.4 * n2, 0, 1)); f1, f2, cid = cells(x * 0.2, y * 0.2, 0 * x, seed=5); rr = 0.10 + 0.34 * hash01(cid, 9) ** 1.6; fr = f1 + 0.13 * tn(w, h, 60, 30, 4, 91, 0.65) + 0.05 * n3; li = ss(rr, rr - 0.09, fr) * (hash01(cid, 4) > 0.74) * ss(26, 14, Y) * ss(0.35, 0.8, z) * np.clip(0.62 + 0.35 * n2, 0.1, 1); mid = ss(rr * 0.62, rr * 0.25, fr); C = mix(C, mix(H.LICHEN * 0.72, C * 0.80, mid * 0.8), li * 0.55)
    flood = ss(19, 24, Y); C = mix(C, mix(C * 0.72, c3(0.335, 0.265, 0.185), 0.45 + 0.1 * n2), flood * 0.75); C = C * (1 - 0.30 * np.exp(-((Y - 23) / 1.2) ** 2))[..., None]; wet = ss(31, 37, Y); C = C * (1 - 0.42 * wet)[..., None]
    wd = np.exp(-((Y - 37.0) / 4.2) ** 2) * np.clip(0.75 + 0.45 * n2 + 0.25 * tn(w, h, 200, 10, 3, 90), 0, 1); C = mix(C, mix(c3(0.100, 0.112, 0.062), c3(0.182, 0.190, 0.108), np.clip(0.4 + 0.3 * n3, 0, 1)), np.clip(wd * 1.15, 0, 1) * 0.9); z = z + 0.35 * wd * (0.5 + 0.3 * n3); sl = ss(39, 46, Y); C = mix(C, c3(0.165, 0.155, 0.10) * (0.94 + 0.08 * n2)[..., None], sl * 0.72); z = z * (1 - 0.45 * sl)
    mo = ss(0.7, 1.5, n1 + 0.45 * n2) * jn * (1 - flood); C = mix(C, H.MOSS, mo * 0.7); bl = ndimage.gaussian_filter(z, 1.1 * d, mode=('nearest', 'wrap')); ao = np.clip(1 - 0.75 * np.clip(bl - z, 0, 1), 0.3, 1)
    return dict(color=np.clip(C * (0.68 + 0.32 * ao)[..., None], 0, 1), rough=np.clip(0.88 - 0.30 * wet + 0.12 * wd + 0.03 * n3, 0.3, 1), height=ndimage.gaussian_filter(z, 0.6, mode=('nearest', 'wrap')), ao=ao, d=d, strength=0.9)


def screed_sheet(Z=1024, S=100.0):
    """100 u square: concrete struck off with a board, walked on and rained on for years: the skin washed off the sand and pea gravel, faint trowel sweeps, dust and a
    thin growth in the pores. Nothing in it is large enough to be recognised again: big stains, cracks and joints are the models' own. Floors, roof, pier tops"""
    d = Z / S; y, x = (np.mgrid[0:Z, 0:Z].astype(np.float32) + 0.5) / d; n1, n2, n3 = tn(Z, Z, 7, 7, 5, 101), tn(Z, Z, 18, 18, 5, 102), tn(Z, Z, 256, 256, 2, 103); sw = tn(Z, Z, 5, 60, 4, 104); f, r_, k = gravel(x, y, S, 5200, 0.16, 0.42, 6); wash = ss(-0.5, 1.2, n1 * 0.5 + n2 * 0.7); st = ss(1.0, 0.62, f) * wash
    z = 0.05 * n1 + 0.045 * n2 + 0.010 * sw + 0.022 * n3 + 0.10 * st * np.sqrt(np.clip(1 - f ** 2, 0, 1)); c = mix(c3(0.425, 0.408, 0.362), c3(0.352, 0.340, 0.303), np.clip(0.5 + 0.20 * n1 + 0.14 * sw + 0.12 * n2, 0, 1)) * (0.965 + 0.045 * n3)[..., None]; c = mix(c, mix(c3(0.47, 0.445, 0.385), c3(0.285, 0.272, 0.243), hash01(k, 3)), st * 0.55)
    low = ss(0.3, -1.7, n1 * 0.7 + n2 * 0.6 + 0.25 * n3); c = mix(c, c3(0.300, 0.262, 0.207) * (0.95 + 0.07 * n3)[..., None], low * 0.50); gr = ss(0.3, 1.9, tn(Z, Z, 11, 11, 5, 107, 0.65) + 0.45 * n2 + 0.30 * n3 - 0.5 * st); c = mix(c, c3(0.222, 0.225, 0.165) * (0.92 + 0.12 * n3)[..., None], gr * 0.32); z = z + 0.05 * gr * (0.6 + 0.4 * n3)
    pit = ss(1.8, 2.4, tn(Z, Z, 170, 170, 2, 106)); z = z - 0.12 * pit; c = c * (1 - 0.45 * pit)[..., None]; bl = ndimage.gaussian_filter(z, 6, mode='wrap'); ao = np.clip(1 - 1.5 * np.clip(bl - z, 0, 1), 0.4, 1)
    return dict(color=np.clip(c * (0.75 + 0.25 * ao)[..., None], 0, 1), rough=np.clip(0.90 - 0.08 * low + 0.04 * gr, 0.3, 1), height=ndimage.gaussian_filter(z, 0.55, mode='wrap'), ao=ao, d=d, strength=1.0)


def gravel(x, y, S, n, r0, r1, seed, skew=2.0):
    """n stones strewn over an S x S tile (it wraps), radii r0..r1, most of them small: -> (distance / radius of the stone nearest by that measure, that radius, its number)"""
    from scipy.spatial import cKDTree
    g = np.random.RandomState(seed); P = g.uniform(0, S, (n, 2)); R = r0 + (r1 - r0) * g.rand(n) ** skew; w = 0.10 * tn(x.shape[1], x.shape[0], 90, 90, 3, seed + 1).ravel(); Q = np.stack([(x.ravel() + w * r1) % S, (y.ravel() - w * r1) % S], 1); dd, i = cKDTree(P, boxsize=S).query(Q, k=5, distance_upper_bound=S, workers=2); a = g.uniform(0, 3.14, n)[i]; e = g.uniform(1.0, 1.6, n)[i]
    v = (Q[:, None] - P[i] + S / 2) % S - S / 2; q = np.hypot(v[..., 0] * np.cos(a) + v[..., 1] * np.sin(a), (v[..., 1] * np.cos(a) - v[..., 0] * np.sin(a)) * e) / R[i]; k = q.argmin(1); t = np.arange(len(k)); return q[t, k].reshape(x.shape).astype(np.float32), R[i[t, k]].reshape(x.shape).astype(np.float32), i[t, k].reshape(x.shape)


def broken_sheet(Z=1024, S=64.0):
    """64 u square, 16 px a unit: concrete where it broke: river gravel standing out of a gritty mortar, the sockets of the stones that came out, ragged steps. Craters,
    chips, the shot-away corners and the rubble"""
    d = Z / S; y, x = (np.mgrid[0:Z, 0:Z].astype(np.float32) + 0.5) / d; n1, n2, n3 = tn(Z, Z, 5, 5, 5, 141, 0.6), tn(Z, Z, 26, 26, 4, 142), tn(Z, Z, 340, 340, 2, 143); f, R, k = gravel(x, y, S, 1500, 0.28, 0.95, 144); f2, R2, k2 = gravel(x, y, S, 9000, 0.09, 0.24, 145)
    h_ = hash01(k, 3); f = f + 0.05 * n2; st = ss(1.03, 0.93, f) * (h_ < 0.74); so = ss(1.03, 0.90, f) * (h_ >= 0.74); s2 = ss(1.05, 0.8, f2) * (1 - st) * (1 - so); rnd = np.sqrt(np.clip(1 - f ** 2, 0, 1))
    z = 0.20 * n1 + 0.09 * n2 + 0.045 * n3; z = z + st * (R * (0.10 + 0.42 * rnd * hash01(k, 5)) + 0.02 * n3 - 0.045 * n3) - so * R * 0.45 * rnd + 0.07 * s2 * np.sqrt(np.clip(1 - f2 ** 2, 0, 1)); c = mix(c3(0.430, 0.408, 0.355), c3(0.345, 0.326, 0.283), np.clip(0.42 + 0.20 * n1 + 0.16 * n2, 0, 1)) * (0.95 + 0.08 * n3)[..., None]
    pal = np.array([[0.355, 0.335, 0.295], [0.455, 0.430, 0.372], [0.285, 0.275, 0.252], [0.405, 0.350, 0.283], [0.315, 0.318, 0.300], [0.500, 0.478, 0.425]], np.float32); c = mix(c, pal[(hash01(k, 7) * 5.999).astype(int)] * (0.94 + 0.07 * n2 + 0.03 * n3)[..., None], st * 0.92); c = mix(c, pal[(hash01(k2, 8) * 5.999).astype(int)] * 0.95, s2 * 0.6)
    ring = np.exp(-((f - 1.05) / 0.10) ** 2) * (st + 0.4 * (1 - st - so)).clip(0, 1); c = c * (1 - 0.30 * ring - 0.30 * so)[..., None]; dirt = ss(0.2, 1.8, tn(Z, Z, 7, 7, 5, 146) + 0.4 * n2); c = mix(c, c3(0.235, 0.215, 0.165), dirt * 0.45); bl = ndimage.gaussian_filter(z, 0.5 * d, mode='wrap'); ao = np.clip(1 - 1.4 * np.clip(bl - z, 0, 1), 0.35, 1)
    return dict(color=np.clip(c * (0.62 + 0.38 * ao)[..., None], 0, 1), rough=np.clip(0.93 - 0.10 * st, 0.4, 1), height=ndimage.gaussian_filter(z, 0.6, mode='wrap'), ao=ao, d=d, strength=0.9)


TILES = dict(tv_steel=steel_sheet, tv_lace=lace_sheet, tv_plank=plank_sheet, tv_concrete=concrete_sheet, tv_ashlar=ashlar_sheet, tv_screed=screed_sheet, tv_broken=broken_sheet)
for _k, _f in TILES.items(): K.tile(_k, _f, **(dict(alpha=True, backfaces=True) if _k == 'tv_lace' else {}))


# ---------------------------------------------------------------- geometry on the tiles
def sb(band, a=None, b=None):
    """tv_steel: (v at the first point, v at the second) of a section edge laid on a band; no numbers = the whole band"""
    t, h = SB[band]; return (t + (0.12 if a is None else a), t + (h - 0.12 if b is None else b))


def pb(k, a=0.0, b=BW):
    """tv_plank: board k, from a to b across it"""
    return ((k % NB) * BW + a, (k % NB) * BW + b)


TS = {'tv_steel': (100.0, 100.0), 'tv_plank': (160.0, 80.0), 'tv_lace': (40.0, 10.0), 'tv_concrete': (200.0, 200.0), 'tv_ashlar': (224.0, 112.0), 'tv_screed': (100.0, 100.0), 'tv_broken': (64.0, 64.0)}


def bar(p0, p1, poly, maps, key='tv_steel', off=0.0, up=(0, 0, 1), caps=None, soft=(), seed=0, one=0):
    """a rolled or sawn section run from p0 to p1. poly: closed outline (y, z) in the member's frame, anticlockwise (z toward `up`); maps: per edge
    (v0, v1) in units on the sheet, None = not drawn (nothing sees it); soft: edges that are chamfers (their shading blends into
    the faces beside them); caps: (u, v, k) = the ends, laid on the sheet at (u, v) + (y, z) * k, one = 1: only the far end"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); d = p1 - p0; L = np.linalg.norm(d); R = geo.look_frame(d, up); P = np.asarray(poly, float); n = len(P); SU, SV = TS[key]; e = np.roll(P, -1, 0) - P; N = np.stack([e[:, 1], -e[:, 0]], 1); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    V, NN, T, F = [], [], [], []
    for i in range(n):
        if maps[i] is None: continue
        j = (i + 1) % n; na, nb = (N[i - 1], N[j]) if i in soft else (N[i], N[i]); k = len(V)
        for x in (0.0, L):
            for q, m_, v in ((P[i], na, maps[i][0]), (P[j], nb, maps[i][1])): V.append(p0 + R @ [x, *q]); NN.append(R @ [0, *m_]); T.append([(x + off) / SU, v / SV])
        F += [[k, k + 2, k + 3], [k, k + 3, k + 1]]
    if caps:
        u, v, k = caps[:3]; tri = [[0, i, i + 1] for i in range(1, n - 1)] if len(caps) < 4 else geo.ear_clip(P)
        for x, s in ((0.0, -1), (L, 1))[one:]:
            b = len(V)
            for q in P: V.append(p0 + R @ [x, *q]); NN.append(R @ [s, 0, 0]); T.append([(u + q[0] * k) / SU, (v - q[1] * k) / SV])
            F += [[b + a for a in (t if s > 0 else t[::-1])] for t in tri]
    m = geo.Mesh(); m.V, m.N, m.T, m.F = np.array(V), np.array(NN), np.array(T), np.array(F, np.int64); q = np.einsum('ij,ij->i', m.face_normals(), m.N[m.F[:, 0]] + m.N[m.F[:, 1]] + m.N[m.F[:, 2]]) < 0; m.F[q] = m.F[q][:, ::-1]
    m.charts = [dict(w=L, h=1.0, mat='~' + key)]; m.FC = np.zeros(len(F), np.int64); m.parts = [frame(seed=seed)]; m.FP = np.zeros(len(F), np.int64); return m


def tquad(a, b, c, d, uv, key, n=None):
    """one flat piece on a tile: corners a b c d round it, uv in units; n = the side it faces"""
    V = np.array([a, b, c, d], float); N = np.cross(V[1] - V[0], V[2] - V[0]); f = [[0, 1, 2], [0, 2, 3]]
    if n is not None and N @ np.asarray(n, float) < 0: N = -N; f = [[0, 2, 1], [0, 3, 2]]
    m = geo.Mesh(); m.V = V; m.N = np.tile(N / np.linalg.norm(N), (4, 1)); m.T = np.array(uv, float) / TS[key]; m.F = np.array(f, np.int64); m.charts = [dict(w=1.0, h=1.0, mat='~' + key)]; m.FC = np.zeros(2, np.int64); m.parts = [frame()]; m.FP = np.zeros(2, np.int64); return m


def rect(w, h, z=0.0, y=0.0): return [(y - w / 2, z - h / 2), (y + w / 2, z - h / 2), (y + w / 2, z + h / 2), (y - w / 2, z + h / 2)]


def channel(h, D, f, t=0.7, z=0.0):
    """a rolled channel standing on edge: web at y = h (either sign), flanges turned inwards"""
    a = abs(h); p = [(a, z - D / 2), (a, z + D / 2), (a - f, z + D / 2), (a - f, z + D / 2 - t), (a - t, z + D / 2 - t), (a - t, z - D / 2 + t), (a - f, z - D / 2 + t), (a - f, z - D / 2)]
    return p


def mirror(P, M):
    """section and its map mirrored left to right (kept anticlockwise)"""
    n = len(P); return [(-P[-i % n][0], P[-i % n][1]) for i in range(n)], [M[n - 1 - i][::-1] if M[n - 1 - i] else None for i in range(n)]


def member(p0, p1, half, D, f, off, lod, up, web='web', lace=(1, -1), dome=None):
    """built-up member: two channels back to back, tied by lacing bars across the open sides; p0 is its upper end. dome (side y, z0, z1): real
    rivet heads on that web between two heights, on the sheet's own rivets"""
    m = geo.Mesh(); p0, p1 = np.asarray(p0, float), np.asarray(p1, float); d = p1 - p0; L = np.linalg.norm(d); R = geo.look_frame(d, up); wd = SB[web][1]
    if lod < 2:
        F_, I_, T_ = sb('flange', 0.1, 0.1 + f), sb('plate', 1, 1 + D), sb('plate', 0, 0.7); P, M = channel(half, D, f), [sb(web), F_, T_, F_, I_, F_, T_, F_]
        if lod: P, M = rect(0.7, D, y=half - 0.35), [None, sb(web), None, I_]
        for s in (-1, 1): m.add(bar(p0, p1, *((P, M) if s > 0 else mirror(P, M)), off=off, up=up))
        if dome and lod == 0:
            Q = []; s_, za, zb = dome; w0, w1 = sb(web); n0 = R @ [0, s_, 0]
            for v, x0 in ((1.15, 0.0), (7.85, 5.0)):
                z_ = (v + SB[web][0] - w0) / (w1 - w0) * D - D / 2; Q += [q for q in (p0 + R @ [x, s_ * half, z_] for x in np.arange((x0 - off) % 10.0, L, 10.0)) if za < q[2] < zb]
            m.add(heads(Q, n0, 0.66, 0.42, 5))
        for q in lace:
            c = [p0 + R @ [x, y, q * (D / 2 + 0.62)] for x, y in ((0, -half), (L, -half), (L, half), (0, half))]; m.add(tquad(*c, [(off, 0.05), (off + L, 0.05), (off + L, 9.95), (off, 9.95)], 'tv_lace', R @ [0, 0, q]))
    else:
        L_ = sb('laced'); m.add(bar(p0, p1, rect(2 * half, D), [L_ if -1 in lace else sb('under'), sb(web), L_ if 1 in lace else sb('cover'), sb(web)[::-1]], off=off, up=up))
    return m


def ibeam(p0, p1, D, B, tw, tf, z, band, off=0.0, lod=0):
    """plate girder or rolled joist: web, two flanges; z = its top"""
    w = B / 2; a = tw / 2; P = [(-w, z - D), (w, z - D), (w, z - D + tf), (a, z - D + tf), (a, z - tf), (w, z - tf), (w, z), (-w, z), (-w, z - tf), (-a, z - tf), (-a, z - D + tf), (-w, z - D + tf)]
    if lod < 2: g = sb(band); f = sb('under', 0.1, 0.1 + (B - tw) / 2); e = sb('plate', 0, tf); M = [sb('under'), e, f, g[::-1], f, e, sb('under'), e, f, g, f, e]; return bar(p0, p1, P, M, off=off)
    return bar(p0, p1, rect(B * 0.7, D, z - D / 2), [sb('under'), sb(band)[::-1], None, sb(band)], off=off)


def angle_iron(p0, p1, a, t=0.5, off=0.0, up=(0, 0, 1), lod=0):
    """rolled angle: one leg flat, one standing"""
    if lod >= 2: return bar(p0, p1, rect(a, t * 2), [sb('under', 0, a), None, sb('angle'), None], off=off, up=up)
    P = [(-a / 2, 0), (a / 2, 0), (a / 2, t), (-a / 2 + t, t), (-a / 2 + t, a), (-a / 2, a)]; g = sb('angle'); e = sb('plate', 0, t); return bar(p0, p1, P, [sb('under', 0, a), e, g, g, e, g], off=off, up=up)


def buckled(a, b, w, off, lod):
    """a wind brace bent by a near miss: nearly straight arms, the bend taken up in a short stretch where the angle also rolled over"""
    u = np.array([-1, -.42, -.20, -.07, .05, .17, .38, 1.0] if lod == 0 else [-1, -.30, -.05, .20, 1.0] if lod == 1 else [-1, 0, 1.0]); f = lambda q: 1 - (np.sqrt((q + .03) ** 2 + 0.02) - 0.14) / 0.90; s = np.clip(f(u), 0, 1); s[[0, -1]] = 0; P = (a + b) / 2 + u[:, None] * (b - a) / 2 + s[:, None] * np.array([4.5, 5.0, -8.5]); d = (b - a) / np.linalg.norm(b - a); T = np.gradient(P, axis=0); T[0], T[-1] = P[1] - P[0], P[-1] - P[-2]; m = geo.Mesh(); t = 0.5; g, pl = sb('angle'), sb('plate', 0, t)
    S = [(-w / 2, 0), (w / 2, 0), (w / 2, t), (-w / 2 + t, t), (-w / 2 + t, w), (-w / 2, w)] if lod < 2 else [(-w / 2, 0), (w / 2, 0), (w / 2, 2 * t), (-w / 2, 2 * t)]; M = [sb('under', 0, w), pl, g, g, pl, g] if lod < 2 else [sb('under', 0, w), None, g, None]; tw = np.radians(34 * np.exp(-(u / 0.22) ** 2)); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); V = []
    for p, q, c in zip(P, T, tw): R = geo.look_frame(q) @ rot('x', np.degrees(c)); V.append(p + np.array([[0, y, z] for y, z in S]) @ R.T)
    V = np.array(V); n = len(S)
    for i in range(n):
        if M[i] is None: continue
        s_ = geo.surface(V[:, [i, (i + 1) % n]], '~tv_steel', frame()); s_.T = np.stack([(np.repeat(L, 2) + off) / 100, np.tile(M[i], len(L)) / 100], 1); c = V[:, [i, (i + 1) % n]].mean(1) - V.mean(1)
        e = S[(i + 1) % n][0] - S[i][0], S[(i + 1) % n][1] - S[i][1]; R0 = geo.look_frame(T[0]); o = R0 @ [0, e[1], -e[0]]
        if (s_.face_normals()[:2] @ o).sum() < 0: s_.F = s_.F[:, ::-1]
        m.add(s_.recompute_normals(angle=60))
    return m


def board(p0, p1, w, t, k, off, r=0.35, up=(0, 0, 1), under=True, ends=True, both=False, lod=0, one=0):
    """a sawn board or baulk, its arrises rounded by feet and weather. k picks the board of the sheet"""
    a, b = w / 2, t / 2; e = min(3.0, BW / 2); K_ = pb(k, (BW - min(w, BW)) / 2 + 0.05, (BW + min(w, BW)) / 2 - 0.05); S0, S1 = pb(k, 0.2, 0.2 + min(t, 6.0)), pb(k, BW - 0.2, BW - 0.2 - min(t, 6.0)); cap = (k * 23.0 % 144 + 8, NB * BW + BW / 2, 0.95 if max(w, t) < BW else 0.9 * BW / max(w, t)) if ends else None
    if lod: return bar(p0, p1, rect(w, t), [K_ if under else None, S1[::-1], K_[::-1], S0], 'tv_plank', off, up, cap if lod < 2 else None, one=one)
    if not both: P = [(-a, -b), (a, -b), (a, b - r), (a - r, b), (-a + r, b), (-a, b - r)]; M = [K_ if under else None, S1[::-1], pb(k, BW - 0.1, BW - 0.5), K_[::-1], pb(k, 0.5, 0.1), S0]; so = (2, 4)
    else: P = [(-a + r, -b), (a - r, -b), (a, -b + r), (a, b - r), (a - r, b), (-a + r, b), (-a, b - r), (-a, -b + r)]; q = pb(k, BW - 0.1, BW - 0.5); q0 = pb(k, 0.5, 0.1); M = [K_, q, S1[::-1], q, K_[::-1], q0, S0, q0]; so = (1, 3, 5, 7)
    return bar(p0, p1, P, M, 'tv_plank', off, up, cap, soft=so, one=one)


# ---------------------------------------------------------------- joints on the atlas
RV = {}        # chart 'rv' -> rivets as (n, 3) x, y, radius in chart units from the chart's (0, 0) corner


def _rv_h(q, r): return 0.46 * np.sqrt(np.clip(1 - (q / r) ** 2, 0, 1))


def joint(ctx, base=PAINT, light=PAINT_LT, rusty=1.0):
    """riveted plate: rust creeps out of the crevice round every head and runs down (part of the chart that is lower in the world)"""
    n = ctx.n; h = K.hf_of(ctx); src = np.zeros(n, np.float32); tail = np.zeros(n, np.float32); dark = np.zeros(n, np.float32); T, S = ctx.T, ctx.S; big = H.n3(ctx, 0.07, 4, 301); mid = H.n3(ctx, 0.35, 4, 302); fine = H.n3(ctx, 2.2, 3, 303)
    for c in np.unique(ctx.chart):
        i = ctx.chart_info[c]; s = ctx.chart == c; x, y = S[s, 0], S[s, 1]; up = i.get('vup', 1)
        for (rx, ry, rr) in RV.get(i.get('rv'), ()):
            q = np.hypot(x - rx, y - ry); d = _rv_h(q, rr); h[s] = np.maximum(h[s], d + (h[s] * (q > rr))); w = 0.35 + 0.9 * float(hash01(np.array([int(rx * 31 + ry * 17)]), 3)[0]); src[s] += np.clip(1 - np.abs(q - rr) / 0.45, 0, 1) * w; dark[s] = np.maximum(dark[s], np.clip(1 - (q - rr) / 0.3, 0, 1) * (q > rr) * 0.6); dn = (ry - y) * up
            tail[s] += np.exp(-np.clip(dn, 0, 99) / (1.5 + 3.5 * w)) * np.exp(-((x - rx + 0.25 * np.sin(dn * 1.3 + rx)) / 0.5) ** 2) * (dn > 0) * w * 0.7
    low = np.clip(K.cparam(ctx, 'low'), 0, 1); run = H.n3(ctx, 1.1, 3, 306, sz=0.05); R = src * (0.4 + mid) + tail * (0.5 + 0.8 * fine) + 1.2 * ctx.cav * mid + 0.95 * ss(0.48, 0.92, big * 0.75 + mid * 0.30 + 0.14 * low) + 0.55 * ctx.edge * ss(0.35, 0.65, mid); R = R * rusty
    scab = ss(0.44, 0.62, R + 0.35 * (mid - 0.5) + 0.12 * (fine - .5)); lead = ss(0.32, 0.42, R + 0.35 * (mid - 0.5)) * (1 - scab); c = mix(base, light, np.clip(0.4 + 1.3 * (big - 0.5) + 0.4 * (mid - .5), 0, 1)) * (0.94 + 0.12 * fine)[:, None]
    c = mix(c, c * 0.72, ss(0.52, 0.8, run) * 0.5); c = mix(c, c3(0.33, 0.26, 0.185), np.clip(R, 0, 1) * 0.5); c = mix(c, LEAD, lead * 0.35); rc = mix(RUST, RUST_LT, np.clip(0.1 + 1.0 * fine + 0.5 * (mid - .5), 0, 1)); rc = mix(rc, RUST_DK, np.clip(1.3 * big - 0.3, 0, 1) * 0.7); c = mix(c, rc, scab)
    pk = np.zeros(n, np.float32)
    for c_ in np.unique(ctx.chart):                                            # bullet strikes: a dished bright hit with a burst paint ring, gone rusty
        for (px, py, pr) in ctx.chart_info[c_].get('hits', ()): s = ctx.chart == c_; q = np.hypot(S[s, 0] - px, S[s, 1] - py) / pr; h[s] -= 0.35 * np.clip(1 - q ** 2, 0, 1); h[s] += 0.10 * np.exp(-((q - 1.05) / 0.2) ** 2); pk[s] = np.maximum(pk[s], ss(2.1, 1.3, q + 0.8 * (fine[s] - .5)))
    c = mix(c, mix(RUST_DK, RUST_LT, fine), pk * 0.9); c = c * (1 - 0.65 * dark)[:, None]; c = mix(c, c * 1.3 + 0.02, ctx.edge * 0.35 * (1 - scab)); c, _ = H.stencil(ctx, c)
    return dict(color=np.clip(c * (0.66 + 0.34 * ctx.ao)[:, None], 0, 1), rough=np.clip(0.55 + 0.12 * fine + 0.3 * scab - 0.1 * pk, 0.25, 1), metal=0.0 * scab, height=h + 0.03 * scab * fine - 0.02 * lead + 0.008 * fine)


SH = dict(joint=joint, steel=H.steel)
KIT = K.Kit('tv_bridge', 2048, SH, metal=True, ground=False)


def plate(poly, y0, y1, mat, name, R=None, t=(0, 0, 0), back=True, rim=True, flipu=False, **kw):
    """a flat plate cut to the polygon (x, z), its show face at y1, thickness to y0. chart coordinates: x, z over the polygon's box"""
    P = np.asarray(poly, float); P = P[::-1] if geo.poly_area(P) < 0 else P; n = len(P); lo, hi = P.min(0), P.max(0); e = hi - lo; s = 1 if y1 > y0 else -1; m = geo.Mesh(); tri = np.array(geo.ear_clip(P), np.int64); uv = (P - lo) / e
    if flipu: uv[:, 0] = 1 - uv[:, 0]
    for y, sg, on in ((y1, s, True), (y0, -s, back)):
        if not on: continue
        c = geo.Mesh(); c.V = np.stack([P[:, 0], np.full(n, y), P[:, 1]], 1); c.N = np.tile([0.0, sg, 0], (n, 1)); c.T = uv.copy(); c.F = tri if sg < 0 else tri[:, ::-1]; c.charts = [dict(w=e[0], h=e[1], mat=mat, name=name + '.0', **kw)]; c.FC = np.zeros(len(tri), np.int64); c.parts = [frame()]; c.FP = np.zeros(len(tri), np.int64); m.add(c)
    if rim:
        V, N, T, F = [], [], [], []; q = 0.6 / e.max()
        for i in range(n):
            a, b = P[i], P[(i + 1) % n]; d = b - a; nn = np.array([d[1], 0, -d[0]]) / np.linalg.norm(d); k = len(V); inw = np.array([-nn[0], -nn[2]]) / e * 0.6
            if flipu: inw[0] *= -1
            for w, u in ((a, uv[i]), (b, uv[(i + 1) % n])): V += [[w[0], y1, w[1]], [w[0], y0, w[1]]]; N += [nn, nn]; T += [np.clip(u, 0, 1), np.clip(u + inw, 0, 1)]
            f = [[k, k + 1, k + 3], [k, k + 3, k + 2]]; g = np.cross(np.subtract(V[k + 1], V[k]), np.subtract(V[k + 3], V[k])); F += f if g @ nn > 0 else [z[::-1] for z in f]
        c = geo.Mesh(); c.V, c.N, c.T, c.F = np.array(V, float), np.array(N, float), np.array(T, float), np.array(F, np.int64); c.charts = [dict(w=e[0], h=e[1], mat=mat, name=name + '.0', **kw)]; c.FC = np.zeros(len(F), np.int64); c.parts = [frame()]; c.FP = np.zeros(len(F), np.int64); m.add(c)
    return m.transform(R, t)


def heads(P, n, r=0.72, h=0.46, sides=6, mat='rivet', name='tb.rivet'):
    """snap-head rivets as real domes at the points P on a face with normal n"""
    m = geo.Mesh(); one = geo.lathe([(r, -0.02), (r * 0.74, h * 0.72), (0.0, h)], sides, mat); one.N = one.V * [1, 1, 1.5] + [0, 0, 0.25]; one.N /= np.linalg.norm(one.N, axis=1, keepdims=True); R = geo.look_frame(n) @ rot('y', 90)
    for i, p in enumerate(P): m.add(one.copy().transform(R @ rot('z', 17 * i), p))
    named(m, name, dens=1.0)
    for c in m.charts: c['name'] = name + '.0'
    return m


# ---------------------------------------------------------------- truss span
GB = [(-19, -17.5), (19, -17.5), (19, 1.5), (12.6, 15), (-12.6, 15), (-19, 1.5)]                # lower gusset (x, z), upper gusset, end gusset (x inwards)
GT = [(-12.5, 130), (12.5, 130), (21, 142.5), (21, 158.5), (-21, 158.5), (-21, 142.5)]
GE = [(0, -17.5), (18, -17.5), (18, 0), (13.5, 15), (0, 15)]
_ = [(x, z) for z in (-15.6, -1.8) for x in np.arange(-16, 17, 4.0)] + [(s * a, z) for s in (-1, 1) for a, z in ((2.2, 12.6), (8.3, 12.6), (6.6, 8.6), (9.6, 5.0), (4.6, 4.6), (17, -8.6), (12, -8.6), (7, -8.6))] + [(0, 9.0), (0, 4.0), (0, -8.6)]
RB = np.array(_); RV['gb'] = [(x + 19, z + 17.5, 0.72) for x, z in _]
_ = [(x, z) for z in (156.6, 144.6) for x in np.arange(-18, 19, 4.0)] + [(s * a, z) for s in (-1, 1) for a, z in ((9.4, 132.4), (3.6, 132.4), (8.2, 136.4), (2.4, 136.4), (6.8, 140.4), (18, 150.6), (12, 150.6), (6, 150.6))]
RV['gt'] = [(x + 21, z - 130, 0.72) for x, z in _]
_ = [(x, z) for z in (-15.6, -1.8) for x in (2, 6, 10, 14)] + [(3, 12.4), (8.4, 12.4), (2, 8.2), (7, 8.2), (12, 5), (4, 3.6), (4, -8.6), (10, -8.6), (15.5, -8.6)]
RE = np.array(_); RV['ge'] = [(x, z + 17.5, 0.72) for x, z in _]
H.STENCILS.update(load=H.stencil_img(['CHARGE MAX 10 T', 'TRỌNG TẢI 10 T'], 640, 200, color=(0.10, 0.10, 0.095)))


def truss_span(lod=0, L=600.0, Ht=150.0):
    """Warren through-truss: laced channel chords and diagonals, gussets both sides, plate-girder floor beams, rolled joists, hardwood
    deck spiked down, running boards for the wheels, pipe rails strapped to the diagonals. The deck top and every opening are the old ones."""
    m = geo.Mesh(); A = m.add; ty = 88.0; h2 = L / 2; rng = np.random.RandomState(121); xb = np.arange(-h2, h2 + 1, 100.0); xt = xb[:-1] + 50.0; d2 = lod >= 2
    for s in (-1, 1):
        A(member((-h2, s * ty, -8.6), (h2, s * ty, -8.6), 5.5, 15.4, 3.4, 17.0 * (s > 0), lod, (0, 0, 1), 'chord', (1,)))                      # chords
        A(member((-256, s * ty, 149.6), (256, s * ty, 149.6), 5.5, 13.4, 3.4, 40.0 + 20 * s, lod, (0, 0, 1), 'chord', (-1,)))
        if not d2: A(bar((-256.6, s * ty, 156.8), (256.6, s * ty, 156.8), rect(12.6, 0.9), [sb('under'), sb('plate', 0, .9), sb('cover'), sb('plate', 0, .9)], off=11.0 * s, caps=(5, 95, 0.9))); A(bar((-h2, s * ty, -16.7), (h2, s * ty, -16.7), rect(11.8, 0.8), [sb('under'), sb('plate', 0, .8), sb('under'), sb('plate', 0, .8)], off=7.0 * s))
        for x, g in ((-256, -1), (256, 1)): A(tquad((x, s * ty - 5.5, 143), (x, s * ty + 5.5, 143), (x, s * ty + 5.5, 156.4), (x, s * ty - 5.5, 156.4), [(3, 99), (14, 99), (14, 87.4), (3, 87.4)], 'tv_steel', (g, 0, 0)))
        for x, g in ((-h2, -1), (h2, 1)): A(tquad((x, s * ty - 5.5, -16.4), (x, s * ty + 5.5, -16.4), (x, s * ty + 5.5, -1), (x, s * ty - 5.5, -1), [(43, 99), (54, 99), (54, 87.4), (43, 87.4)], 'tv_steel', (g, 0, 0)))
        for j, x in enumerate(xt):
            for g in (-1, 1):
                top, bot = np.array([x + g * 1.7, s * ty, 141.5]), np.array([x + g * 48.0, s * ty, 4.0]); A(member(top, bot, 5.36 - 0.13 * (g > 0), 9.0, 3.0, rng.uniform(0, 100), lod, (g, 0, 0), dome=(-s * g, 15.6, 62.0)))
            if lod < 4:
                for q in (-1, 1) if lod < 3 else (s,): A(plate(GT, 5.6 * q, 6.4 * q, 'joint', 'tb.gt%d' % (j % 2 if q == s else 2), None, (x, s * ty, 0), rim=lod == 0, flipu=(j // 2) % 2 == 1, rv='gt', dens=0.62 if q != s else 0.5, hits=((9, 12, 1.0), (31, 8, 0.8)) if j % 2 else ()))
        for j, x in enumerate(xb):
            e = j in (0, len(xb) - 1); G = GB if not e else (GE if j == 0 else [(-a, b) for a, b in GE][::-1])
            if lod < 4:
                for q in (-1, 1) if lod < 3 else (s,): A(plate(G, 5.6 * q, 6.4 * q, 'joint', ('tb.gb%d' % (j % 3 + 3 * (q == s))) if not e else 'tb.ge%s%d' % ('ab'[j > 0], q == s), None, (x, s * ty, 0), rim=lod == 0, flipu=(j == len(xb) - 1) if e else (j + (s > 0)) % 2 == 1, rv='ge' if e else 'gb', low=1.0, dens=(1.15 if q != s else 0.6), hits=((26, 27, 1.1), (30.5, 24, 0.7), (8, 14, 0.9)) if j % 3 == 1 and not e else ()))
            if lod == 0:                                                 # heads you can see from the deck: the part of the gusset above the curb
                Q = (RE if e else RB) * ([-1, 1] if j == len(xb) - 1 else [1, 1]); Q = Q[Q[:, 1] > 3.0]; A(heads(np.stack([Q[:, 0] + x, np.full(len(Q), s * (ty - 6.4)), Q[:, 1]], 1), (0, -s, 0), sides=5))
    for x, yy, z0 in ((-h2, -1, -13.0), (-h2, 1, -13.0), (h2, -1, -5.0), (h2, 1, -5.0)):              # keeper lugs of the bearings (they lap past the joint, at different heights at each end)
        if lod < 3: A(bar((x - 1, yy * 88.0, z0), (x + np.sign(x) * 4.1, yy * 88.0, z0), rect(8, 2.4), [sb('under', 0, 8), sb('plate', 0, 2.4), sb('cover', 0, 8), sb('plate', 0, 2.4)], caps=(20, 95, 0.9)))
    # overhead: laced struts, crossed angles, knees at the portals
    for j, x in enumerate(xt):
        A(strut(x, lod, 37.0 * j))
        if j < len(xt) - 1 and lod < 3:
            for g in (-1, 1):
                a, b = np.array([x + 4, -g * 82.5, 154.0 + g * 0.35]), np.array([xt[j + 1] - 4, g * 82.5, 154.0 + g * 0.35])
                if j == 2 and g == 1: A(buckled(a, b, 3.4, 11.0 * j, lod)); continue            # one brace buckled by a near miss
                A(angle_iron(a, b, 3.4, off=17.0 * j + 40 * g, lod=lod))
    for s in (-1, 1):
        for x in (xt[0], xt[-1]): A(angle_iron((x, s * 82.4, 116.5), (x, s * 54.0, 146.4), 4.0, 0.6, off=20 * s, up=(1, 0, 0), lod=lod))
    # floor: girders, joists, wind bracing
    for j, x in enumerate(xb):
        xe = x + (5.0 if j == 0 else -5.0 if j == len(xb) - 1 else 0.0); A(ibeam((xe, -82.4, 0), (xe, 82.4, 0), 16.0, 9.0, 0.9, 1.0, -6.0, 'girder', 13.0 * j, lod))
        if lod == 0:
            for y in (-75, -45, -15, 15, 45, 75):
                for g in (-1, 1): p = [(xe + g * 0.45, y, -21), (xe + g * 4.2, y, -21), (xe + g * 4.2, y, -7), (xe + g * 0.45, y, -7)]; [A(tquad(*p, [(y, 88), (y + 4, 88), (y + 4, 99), (y, 99)], 'tv_steel', (0, f, 0)).transform(None, (0, f * 0.2, 0))) for f in (-1, 1)]
    for k, y in enumerate(np.linspace(-60, 60, 5)): A(ibeam((-h2 + .5, y, 0), (h2 - .5, y, 0), 10.0, 6.0, 0.7, 0.8, -4.05, 'stringer', 21.0 * k, lod))
    if lod < 2:
        for j in range(6):
            for g in (-1, 1): A(angle_iron((xb[j] + 7, -g * 80, -20.5 + 0.7 * g), (xb[j + 1] - 7, g * 80, -20.5 + 0.7 * g), 3.0, off=29.0 * j, lod=lod))
    # deck
    n = 48; w = L / n
    if d2:
        A(tquad((-h2, -80, 0), (h2, -80, 0), (h2, 80, 0), (-h2, 80, 0), [(0, 0), (0, 666.7 - 40), (160, 666.7 - 40), (160, 0)], 'tv_plank', (0, 0, 1))); A(tquad((-h2, -80, -4), (h2, -80, -4), (h2, 80, -4), (-h2, 80, -4), [(0, 0), (0, 600), (160, 600), (160, 0)], 'tv_plank', (0, 0, -1)))
    else:
        for i in range(n):
            x = -h2 + (i + 0.5) * w; a = np.tan(np.radians(rng.uniform(-0.5, 0.5))) * 80; dz = rng.uniform(-0.22, 0.22, 2); e = rng.uniform(-0.6, 0.6); x0, x1 = np.clip([x - a, x + a], -h2 + w / 2 - .3, h2 - w / 2 + .3)
            k = rng.randint(NB); f = rng.rand() < 0.5; p0, p1 = (x0, -79.4 + e, -2.05 + dz[0]), (x1, 79.4 + e, -2.05 + dz[1]); wd = w - rng.uniform(0.45, 1.1); b = board(p0, p1, wd, 4.0, k, 0.6 + e, rng.uniform(0.35, 0.75), ends=lod == 0, lod=lod) if not f else board(p1, p0, wd, 4.0, k, 0.6 - e, rng.uniform(0.35, 0.75), ends=lod == 0, lod=lod); A(b)
    for s in (-1, 1):
        for k in range(3):
            for q in (-7.5, 7.5): i = rng.randint(NB); z = 1.0 + rng.uniform(-0.12, 0.12); y = s * 38 + q; A(board((-299.6 + k * 200, y + rng.uniform(-.3, .3), z), (-100.4 + k * 200, y + rng.uniform(-.3, .3), z), 14.0, 2.2, i, rng.uniform(0, 160), 0.5, ends=not d2, under=False, lod=lod))
            A(board((-h2 + .2 + k * 200, s * 77, 3.5), (-h2 + 199.8 + k * 200, s * 77, 3.5), 6.0, 7.0, (k + 1 + s) % NB, 31.0 * k, 0.8, under=False, ends=not d2, lod=lod))                 # curb baulks, butted
        if lod == 0:
            A(heads([(x, s * 77, 7.0) for x in np.arange(-287.5, 300, 50.0)], (0, 0, 1), 1.15, 0.5, 6, 'steel', 'tb.bolt'))
    # rails: two runs of old water pipe, screwed together, strapped to the diagonals
    for s in (-1, 1):
        for z in (24.0, 42.0):
            X = np.linspace(-h2, h2, 7 if lod == 0 else 2); Y = np.full(len(X), s * 81.3); Zs = np.full(len(X), z)
            if lod == 0 and z == 42.0: Y[3 + s] += s * 1.3; Zs[3 + s] -= 2.4                                     # knocked in by a truck
            A(pipe(np.stack([X, Y, Zs], 1), 1.45, 7 if lod == 0 else (4 if lod == 1 else 3), 13.0 * s + z))
            if lod == 0:
                for x in (-200, 0, 200): p = np.array([x + 20 * s, s * 81.3, z]); A(pipe([p - [2.4, 0, 0], p + [2.4, 0, 0]], 1.95, 7, 5.0, True))
                for x in xb[:-1]:
                    for g in (0, 1): t = (z + 2) / 147.0 * 50; p = np.array([x + t if g == 0 else x + 100 - t, s * 81.3, z]); A(bevel_strap(p, s))
    if lod < 3:                                                        # load plate on each portal
        for s in (-1, 1): A(plate([(-22, 0), (22, 0), (22, 13), (-22, 13)], 0, 0.5, 'splate', 'tb.sign', rot('z', -90 * s), (s * 253.72, 0, 145.2), rim=lod == 0, flipu=True, st=[('load', (0.07, 0.10, 0.93, 0.90))], rv='sign', dens=1.0, white=1))
    if lod < 2:                                                        # steel sheets spiked over broken boards
        for i, (x, y, a) in enumerate(((-137, -4, 4), (96, 3, -7))): A(plate([(-17, -20), (15, -20), (17, -18), (17, 20), (-17, 20)], 0, 0.45, 'tread', 'tb.sheet', rot('z', a) @ rot('x', 90), (x, y, 0.42), back=False, rim=lod == 0, rv='sheet', dens=0.8))
    m.V[:, 2] = np.maximum(m.V[:, 2], -22.0); return K.fit0(m, lod, (-304.1, -94.4, -22.0), (304.1, 94.4, 158.5))


def tread(ctx):
    """plate walked and driven on: brown scale rubbed down to dull steel in the middle and along the scrapes, mud in the corners"""
    S = ctx.S; o = joint(ctx, c3(0.155, 0.125, 0.10), c3(0.22, 0.18, 0.145), 0.6); f, g = H.n3(ctx, 0.35, 4, 391), H.n3(ctx, 2.5, 3, 392); e = np.minimum(np.minimum(S[:, 0], 34 - S[:, 0]), np.minimum(S[:, 1], 40 - S[:, 1])); sc = ss(0.84, 0.97, ridged(S[:, 0] * 0.45 + S[:, 1] * 0.06, S[:, 1] * 0.03, 0 * f, 3, seed=393)); w = np.clip(ss(1.5, 9, e) * ss(0.35, 0.65, f) + 0.6 * sc, 0, 1)
    c = mix(o['color'], c3(0.235, 0.225, 0.21) * (0.85 + 0.3 * g)[:, None], w * 0.75); m = ss(0.50, 0.68, H.n3(ctx, 0.16, 4, 394) + 0.12 * ss(8, 0, e)); c = mix(c, H.MUD * 0.95, m * 0.7); o.update(color=c, rough=np.clip(0.72 - 0.28 * w + 0.25 * m, 0.3, 1), metal=0.5 * w * (1 - m), height=o['height'] - 0.03 * sc); return o


SH['tread'] = tread


def steel_sign(ctx):
    """an enamelled steel plate: cream paint with a dark line round it, chipped and rusting from its bolts and edges"""
    S = ctx.S; o = joint(ctx, c3(0.475, 0.455, 0.390), c3(0.560, 0.540, 0.465), 0.72); W = np.array([[q['w'], q['h']] for q in ctx.chart_info])[ctx.chart]; e = np.minimum(np.minimum(S[:, 0], W[:, 0] - S[:, 0]), np.minimum(S[:, 1], W[:, 1] - S[:, 1])); k = ss(0.62, 0.5, H.n3(ctx, 0.6, 4, 395)); o['color'] = mix(o['color'], c3(0.10, 0.10, 0.095), (np.abs(e - 0.75) < 0.17) * (W.min(1) > 5) * k * 0.8); return o


SH['splate'] = steel_sign
RV['sign'] = [(x, y, 0.6) for x in (1.5, 42.5) for y in (1.5, 11.5)]; RV['sheet'] = [(x, y, 0.8) for x in (2, 17, 32) for y in (2, 14, 27, 38)]
SH['rivet'] = lambda c: joint(c, mix(PAINT, RUST, 0.45), mix(PAINT_LT, RUST_LT, 0.5), 1.2); SH['rusty'] = lambda c: joint(c, RUST, RUST_LT, 1.5)


def strut(x, lod, off):
    """overhead strut: two flat channels with lacing on both faces"""
    m = geo.Mesh()
    if lod >= 2: return bar((x, -83, 151), (x, 83, 151), rect(7, 9), [sb('under', 0, 7), sb('laced'), sb('cover'), sb('laced')], off=off)
    for z, s in ((155.1, 1), (146.9, -1)):
        P = [(-3.5, z - s * 2.4), (-3.5 + .6, z - s * 2.4), (-2.9, z - s * 0.6), (2.9, z - s * 0.6), (2.9, z - s * 2.4), (3.5, z - s * 2.4), (3.5, z), (-3.5, z)]; g = sb('flange', 0, 2.4); e = sb('plate', 0, .6); w = sb('cover', 2, 9); M = [e, g, w, g, e, g, w, g]
        if s < 0: P, M = P[::-1], [M[(6 - i) % 8] for i in range(8)]
        if lod: P = rect(7, 2.0, z - s); M = [w, g, w, g]
        m.add(bar((x, -83, 0), (x, 83, 0), P, M, off=off))
    for s in (-1, 1): m.add(tquad((x + s * 3.62, -83, 146.7), (x + s * 3.62, 83, 146.7), (x + s * 3.62, 83, 155.3), (x + s * 3.62, -83, 155.3), [(off, 10), (off + 166, 10), (off + 166, 0), (off, 0)], 'tv_lace', (s, 0, 0)))
    return m


def pipe(pts, r, sides, off, caps=False):
    """steam pipe on the steel sheet (its plain band)"""
    m = geo.tube(pts, r, sides=sides, mat='~tv_steel', part=frame(), caps=caps); n = (sides + 1) * len(pts); T = m.T.copy(); L = np.linalg.norm(np.diff(np.asarray(pts, float), axis=0), axis=1).sum()
    m.T = np.stack([(off + T[:, 1] * L) / 100, (88 + T[:, 0] * min(6.28 * r, 10)) / 100], 1); m.T[n:] = np.array([[off / 100, 0.93]]) + (T[n:] - 0.5) * 0.02 * r; return m


def bevel_strap(p, s):
    """strap iron bent over the rail and bolted to the member behind it"""
    a = np.radians([-118, -60, 0, 60, 118]); r = 1.75; P = np.zeros((5, 2, 3))
    for j, x in enumerate((-0.7, 0.7)): P[:, j] = np.stack([np.full(5, p[0] + x), p[1] - s * r * np.cos(a), p[2] + r * np.sin(a)], 1)
    P[0, :, 1] += s * 1.2; P[-1, :, 1] += s * 1.2; m = geo.surface(P, 'steel', frame()); f = m.face_normals()
    if (f[:, 1] * -s).sum() < 0: m.F = m.F[:, ::-1]
    return named(m.recompute_normals(angle=60), 'tb.strap')


# ---------------------------------------------------------------- cast concrete with broken arrises
def triangulate(poly, holes=()):
    """ear clipping with holes (each joined to the outline by a bridge): -> (points, triangles)"""
    P = [tuple(q) for q in (poly if geo.poly_area(np.asarray(poly, float)) > 0 else poly[::-1])]
    def cross(a, b, c, d):
        o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]); return o(a, b, c) * o(a, b, d) < -1e-9 and o(c, d, a) * o(c, d, b) < -1e-9
    for h in sorted(holes, key=lambda q: -max(p[0] for p in q)):
        h = [tuple(q) for q in (h if geo.poly_area(np.asarray(h, float)) < 0 else h[::-1])]; k = max(range(len(h)), key=lambda i: h[i][0]); a = h[k]
        for j in sorted(range(len(P)), key=lambda i: (P[i][0] - a[0]) ** 2 + (P[i][1] - a[1]) ** 2):
            if P[j][0] > a[0] and not any(cross(a, P[j], g[i], g[(i + 1) % len(g)]) for g in [P] + [[tuple(q) for q in H_] for H_ in holes] for i in range(len(g))): break
        P = P[:j + 1] + h[k:] + h[:k + 1] + P[j:]
    A = np.array(P, float); return A, np.array(ear(A), np.int64)


def ear(P):
    """ear clipping that keeps its triangles fat: the ear with the best smallest angle goes first; bridged (weakly simple) outlines are fine"""
    n = len(P); idx = list(range(n)); out = []; o = lambda a, b, c: (P[b][0] - P[a][0]) * (P[c][1] - P[a][1]) - (P[b][1] - P[a][1]) * (P[c][0] - P[a][0])
    def score(k):
        a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]; w = o(a, b, c)
        if w <= 1e-7: return -1.0
        Q = P[idx]; f = lambda i, j: (P[j][0] - P[i][0]) * (Q[:, 1] - P[i][1]) - (P[j][1] - P[i][1]) * (Q[:, 0] - P[i][0]); ins = (f(a, b) > -1e-7) & (f(b, c) > -1e-7) & (f(c, a) > -1e-7)
        for r in (a, b, c): ins &= np.abs(Q - P[r]).max(1) > 1e-6
        if ins.any(): return -1.0
        L = [np.hypot(*(P[i] - P[j])) for i, j in ((a, b), (b, c), (c, a))]; return w / max(L) ** 2
    S = [score(k) for k in range(len(idx))]
    while len(idx) > 3:
        k = int(np.argmax(S))
        if S[k] < 0: k = max(range(len(idx)), key=lambda q: o(idx[q - 1], idx[q], idx[(q + 1) % len(idx)]))            # only slivers are left
        out.append([idx[k - 1], idx[k], idx[(k + 1) % len(idx)]]); idx.pop(k); S.pop(k); m = len(idx)
        for q in (k - 1, k % m): S[q % m] = score(q % m)
    out.append(idx); return out


CHAM = 0.5      # width of the plain worn arris; what is wider is a chip


def face_mesh(P3, tri, n, uv, key):
    m = geo.Mesh(); m.V = np.asarray(P3, float); m.F = np.asarray(tri, np.int64); n = np.asarray(n, float); q = m.face_normals() @ n < 0; m.F[q] = m.F[q][:, ::-1]; m.F = m.F[np.linalg.norm(m.face_normals(), axis=1) > 1e-6]; m.N = np.tile(n, (len(m.V), 1)); m.T = np.asarray(uv, float) / TS[key]
    m.charts = [dict(w=1.0, h=1.0, mat='~' + key)]; m.FC = np.zeros(len(m.F), np.int64); m.parts = [frame()]; m.FP = np.zeros(len(m.F), np.int64); return m


def broken(P, F, angle=38, off=(0.0, 0.0)):
    """a fresh break: triangles F over the points P, tv_broken laid on at true scale from the side each triangle faces (no stretching, the seams are lost in
    the gravel), creases sharper than `angle` kept"""
    P = np.asarray(P, float); F = np.asarray(F, np.int64); n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); k = np.linalg.norm(n, axis=1) > 1e-7; F, n = F[k], n[k]; ax = np.abs(n).argmax(1); key = F * 3 + ax[:, None]; u, inv = np.unique(key, return_inverse=True); q, a = u // 3, u % 3
    m = geo.Mesh(); m.V = P[q]; m.T = (np.stack([np.where(a == 0, P[q, 1], P[q, 0]), np.where(a == 2, P[q, 1], P[q, 2])], 1) + np.asarray(off) + a[:, None] * 17.3) / TS['tv_broken']; m.F = inv.reshape(F.shape); m.charts = [dict(w=1.0, h=1.0, mat='~tv_broken')]; m.FC = np.zeros(len(F), np.int64); m.parts = [frame()]; m.FP = np.zeros(len(F), np.int64); m.N = np.zeros_like(m.V); return m.recompute_normals(angle=angle)


def chips(L, seed, n, big, lod, marks=()):
    """what broke off an arris of length L: -> [(s points, how far it eats into face A, into face B, depth of the scoop)], ends included (0 there); sizes in units, up
    to `big`. LOD1 keeps the largest third with fewer points, so the skyline does not jump"""
    if lod > 1: return []
    r = np.random.RandomState(int(seed) % 100003); ev = []; last = 0.4
    for c in np.sort(r.uniform(0.03, 0.97, n)) * L:
        z = big * r.uniform(0.18, 1.0) ** 1.7; w = z * r.uniform(1.2, 2.8) + 0.9; k = 2 if z < 1.5 else (3 if z < 2.8 else 5); t = np.sort(np.clip((np.arange(k) + 0.5) / k + r.uniform(-0.3, 0.3, k) / k, 0.06, 0.94)); hump = np.sin(np.pi * np.clip(t + r.uniform(-0.18, 0.18), 0.08, 0.92)) ** 0.6; a, b = r.uniform(0.55, 1.15, 2) * z; a, b = a * hump * r.uniform(0.55, 1.15, k), b * hump * r.uniform(0.55, 1.15, k); d = 0.34 * z * hump * r.uniform(0.5, 1.2, k)
        if c - w / 2 < last or c + w / 2 > L - 0.4 or any(c - w / 2 - 0.5 < x < c + w / 2 + 0.5 for x in marks): continue
        last = c + w / 2 + 0.6; ev.append((z, np.r_[c - w / 2, c - w / 2 + w * t, c + w / 2], np.r_[0, a, 0], np.r_[0, b, 0], np.r_[0, d, 0]))
    if lod:
        keep = sorted((e[0] for e in ev), reverse=True)[:int(len(ev) * 0.34 + 0.5)]; ev = [e for e in ev if e[0] in keep and e[0] > 1.6]
        ev = [e if len(e[1]) <= 4 else (e[0], *[x[[0, 1 + int(np.argmax(e[2][1:-1] + e[3][1:-1])), len(x) - 1]] for x in e[1:]]) for e in ev]
    return [e[1:] for e in ev]


def arris(L, ev, at, inA, inB, nA, nB, r, uv, seed, marks=(), mitre=False):
    """one arris between two faces. at(s) -> the sharp edge's points; inA / inB: unit steps from the edge into face A / B; ev: chips(); uv(P): the neighbour's picture for the
    unbroken stretches. -> (points on A, points on B, mesh). The unbroken stretch is one narrow chamfer shaded round; only a chip shows gravel"""
    S, A, B, br = [0.0], [r], [r], []; m = geo.Mesh()
    for s, a, b, d in ev: S += list(s); A += list(r + a); B += list(r + b); br.append((len(S) - len(s), len(S), d))
    for x in marks:
        k = int(np.searchsorted(S, x)); S.insert(k, x); A.insert(k, r); B.insert(k, r); br = [(i + (i >= k), j + (i >= k), d) for i, j, d in br]
    S.append(L); A.append(r); B.append(r); S, A, B = np.array(S), np.array(A), np.array(B); tA = S / L * (L + 2 * r) - r if mitre else S
    PA, PB = at(tA) + inA * A[:, None], at(S) + inB * B[:, None]; plain = [i for i in range(len(S) - 1) if not any(j <= i < k - 1 for j, k, _ in br)]
    V = np.concatenate([PA, PB]); n = len(S); F = [f for i in plain for f in ((i, i + 1, n + i + 1), (i, n + i + 1, n + i))]; T, key = uv(V); c = geo.Mesh(); F = np.array(F, np.int64)
    if len(F):
        c.V, c.N, c.T, c.F = V, np.concatenate([np.tile(nA * 0.92 + nB * 0.25, (n, 1)), np.tile(nB * 0.92 + nA * 0.25, (n, 1))]), np.asarray(T, float) / TS[key], F; c.N /= np.linalg.norm(c.N, axis=1, keepdims=True); c.charts = [dict(w=1.0, h=1.0, mat='~' + key)]; c.FC = np.zeros(len(F), np.int64); c.parts = [frame()]; c.FP = np.zeros(len(F), np.int64)
        if (c.face_normals() @ (nA + nB)).sum() < 0: c.F = c.F[:, ::-1]
        m.add(c)
    rg = np.random.RandomState(int(seed * 7 + 5) % 100003)
    for i, j, d in br:
        k = j - i; w = rg.uniform(0.34, 0.66, k)[:, None]; M = PA[i:j] * w + PB[i:j] * (1 - w) - (nA + nB) / 2 ** .5 * d[:, None]; Q = np.concatenate([PA[i:j], PB[i:j], M]); f = [(0, k, 2 * k + 1), (0, 2 * k + 1, 1), (k, k + 1, 2 * k + 1)]
        for q in range(1, k - 2): f += [(q, 2 * k + q, 2 * k + q + 1), (q, 2 * k + q + 1, q + 1), (2 * k + q, k + q, k + q + 1), (2 * k + q, k + q + 1, 2 * k + q + 1)]
        e = k - 2; f += [(e, 2 * k + e, k - 1), (2 * k + e, k + e, 2 * k - 1), (k - 1, 2 * k + e, 2 * k - 1)]; f = np.array(f); g = np.cross(Q[f[:, 1]] - Q[f[:, 0]], Q[f[:, 2]] - Q[f[:, 0]])
        m.add(broken(Q, f if (g @ (nA + nB)).sum() > 0 else f[:, ::-1], 34, (seed * 3.1 % 60, 0)))
    return PA, PB, m


def slice_tris(Q, tri, ax, c):
    """triangles cut along the line x[ax] = c: -> (points, triangles below, triangles above)"""
    Q = [tuple(q) for q in Q]; lo, hi = [], []
    for t in tri:
        s = [Q[i][ax] - c for i in t]
        if max(s) < 1e-6: lo.append(list(t)); continue
        if min(s) > -1e-6: hi.append(list(t)); continue
        a, b = [], []
        for i in range(3):
            j = (i + 1) % 3; p, q = t[i], t[j]
            if s[i] <= 1e-6: a.append(p)
            if s[i] >= -1e-6: b.append(p)
            if (s[i] < -1e-6 and s[j] > 1e-6) or (s[i] > 1e-6 and s[j] < -1e-6): k = s[i] / (s[i] - s[j]); Q.append(tuple(np.array(Q[p]) * (1 - k) + np.array(Q[q]) * k)); a.append(len(Q) - 1); b.append(len(Q) - 1)
        for g, o in ((a, lo), (b, hi)): o += [[g[0], g[i], g[i + 1]] for i in range(1, len(g) - 1)]
    return np.array(Q, float), lo, hi


def cbox(lo, hi, uvf, seed=1, r=0.8, n=0.035, big=4.0, skip=(), cut=None, holes=None, lod=0, extra=(), seams=None, rims=None, hits=None):
    """a cast block whose arrises are chipped the way they break: n chips per unit of length, up to about `big` x r deep, narrow worn chamfers between them.
    uvf(P, axis, sign) -> (uv in units, tile key); skip: faces nothing sees; holes {(axis, sign): [(u0, v0, u1, v1)]} in the face's own (u, v) = the other two
    axes in order; cut {(sx, sy): (x top, y top, x bottom, y bottom)}: that upright corner is broken off, a rough bowl from the top cut to the bottom cut;
    seams ([x ...], [y ...]): the top face is poured in bays that end there, 0.8 u of joint between them (uvf is asked bay by bay); rims: a dict that takes the inner line of every opening; hits {(axis, sign): [(u, v, r)]}: bullet strikes, left out where they would touch an edge, a chip or another hole"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float); m = geo.Mesh(); big = big * r * 1.1; r = min(r, CHAM) if lod < 2 else 0.0; on = lambda a, s: ('-' if s < 0 else '+') + 'xyz'[a] not in skip; X = lambda a, s: (lo if s < 0 else hi)[a]; ins = lambda a, s: r if on(a, s) else 0.0; E = {}; cut = (cut or {}) if lod < 3 else {}; holes = holes or {}; sm = {e: [q + g for q in at for g in (-0.4, 0.4)] for e, at in enumerate(seams or ()) if at} if lod < 3 else {}
    def ax_n(a, s): v = np.zeros(3); v[a] = s; return v
    def cx(a, s, z):                                              # how much the cut takes off the end s of the edge along a that lies at the signs of `z` (axis -> sign)
        o = 1 - a; k = (s, z[o]) if a == 0 else (z[o], s); c = cut.get(k)
        return 0.0 if c is None else c[a + (0 if z[2] > 0 else 2)]
    for e in range(3):
        a, b = [q for q in range(3) if q != e]
        for sa in (-1, 1):
            for sb_ in (-1, 1):
                if not (on(a, sa) or on(b, sb_)): continue
                z = {a: sa, b: sb_}; c0, c1 = (0, 0) if e == 2 else (cx(e, -1, z), cx(e, 1, z)); s0 = lo[e] + (c0 if c0 else ins(e, -1)); s1 = hi[e] - (c1 if c1 else ins(e, 1))
                if e == 2 and (sa, sb_) in cut: continue
                o = np.zeros(3); o[a], o[b], o[e] = X(a, sa), X(b, sb_), s0; at = lambda s: o + np.asarray(s)[:, None] * np.eye(3)[e]
                if on(a, sa) and on(b, sb_) and r > 0:
                    sd = seed * 131 + e * 17 + sa * 5 + sb_ * 3 + 50; mk = [x - s0 for x in sm.get(e, ()) if s0 + 1 < x < s1 - 1] if b == 2 and sb_ > 0 else []; w = (a, sa) if a != 2 else (b, sb_)
                    PA, PB, g = arris(s1 - s0, chips(s1 - s0, sd, int((s1 - s0) * n + 0.5), big, lod, mk), at, -sb_ * np.eye(3)[b], -sa * np.eye(3)[a], ax_n(a, sa), ax_n(b, sb_), r, lambda P: uvf(P, *w), sd, mk); m.add(g)
                else: PA = PB = at(np.array([0.0, s1 - s0]))
                E[(e, a, sa, b, sb_)] = (PA, PB)
    edge = lambda e, f, sf, g, sg: (E.get((e, f, sf, g, sg)) or [[], []])[0] if f < g else (E.get((e, g, sg, f, sf)) or [[], []])[1]                 # the outline points of edge e on face (f, sf), beside face (g, sg)
    if r > 0:                                                    # the eight corner facets
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    if (sx, sy) in cut or not (on(0, sx) and on(1, sy) and on(2, sz)): continue
                    c = np.array([X(0, sx), X(1, sy), X(2, sz)]); s = np.array([sx, sy, sz]); T3 = np.array([c - s * r * (np.arange(3) != k) for k in range(3)]); uv, key = uvf(T3, 0, sx); f = face_mesh(T3, [[0, 1, 2]], s / 3 ** .5, uv, key); f.N = np.eye(3) * s * 0.8 + s * 0.2; f.N /= np.linalg.norm(f.N, axis=1, keepdims=True); m.add(f)
    CP = {}
    for (sx, sy), (xt_, yt_, xb_, yb_) in cut.items():             # broken corner: columns from the x-edge round to the y-edge, rows from the top face down to the bottom face; the far LODs take every other line of the same bowl
        rg = np.random.RandomState(seed + 7); nc, nr = 8, 8; ex = [E[(0, 1, sy, 2, sz)] for sz in (1, -1)]; ey = [E[(1, 0, sx, 2, sz)] for sz in (1, -1)]; ix, iy = (-1 if sx > 0 else 0), (-1 if sy > 0 else 0)
        c0 = [ex[0][1][ix], ex[0][0][ix], ex[1][0][ix], ex[1][1][ix]]; c1 = [ey[0][1][iy], ey[0][0][iy], ey[1][0][iy], ey[1][1][iy]]; G = np.zeros((nc + 1, nr + 1, 3)); tv_ = np.linspace(0, 1, nr - 1)
        for G_, c in ((0, c0), (nc, c1)): J = rg.uniform(-0.11, 0.11, nr - 1) * (xt_ + yt_) / 2; J[[0, -1]] = 0; ax_ = 0 if G_ == 0 else 1; G[G_] = np.vstack([c[0], [c[1] + (c[2] - c[1]) * t + J[q] * np.eye(3)[ax_] for q, t in enumerate(tv_)], c[3]])        # the break's edge wanders over the side face
        for i in range(1, nc):
            t = i / nc; bow = np.sin(np.pi * t) ** 0.8; G[i] = G[0] * (1 - t) + G[nc] * t; inw = -np.array([sx, sy, 0.0]) / 2 ** .5; pr = np.concatenate([[0.95], 1.05 + 1.75 * np.sin(np.pi * np.clip(tv_ * 0.9 + 0.1, 0, 1)), [0.5]]); amp = 0.165 * (xt_ + yt_) * bow * pr; G[i] += inw * (amp * rg.uniform(0.76, 1.22, nr + 1))[:, None]; dz = rg.uniform(-1.0, 1.0, nr - 1); dz[[0, -1]] = 0; G[i, 1:-1, 2] += dz; G[i, 0, 2] = X(2, 1); G[i, -1, 2] = X(2, -1)
        if lod: G = G[::2][:, [0, 1, 3, 5, 7, 8]] if lod == 1 else G[[0, 3, 5, 8]][:, [0, 1, 4, 7, 8]]
        s = geo.surface(G, 'x', frame())
        if (s.face_normals() @ np.array([sx, sy, 0.3])).sum() < 0: s.F = s.F[:, ::-1]
        m.add(broken(s.V, s.F, 40, (seed * 9.0, 5.0))); CP[(sx, sy)] = G
    for a in range(3):
        u, v = [q for q in range(3) if q != a]
        for sg in (-1, 1):
            if not on(a, sg): continue
            bot, rgt, top, lft = edge(u, a, sg, v, -1), edge(v, a, sg, u, 1), edge(u, a, sg, v, 1)[::-1], edge(v, a, sg, u, -1)[::-1]
            if a == 2:                                                # top and bottom: a broken corner's line goes in between
                j = 0 if sg > 0 else -1; g = lambda sx, sy, rev: [] if (sx, sy) not in cut else [q for q in (CP[(sx, sy)][1:-1, j][::-1] if rev else CP[(sx, sy)][1:-1, j])]
                loop = [*bot, *g(1, -1, False), *rgt, *g(1, 1, True), *top, *g(-1, 1, False), *lft, *g(-1, -1, True)]
            else:
                def side(o, base):                                       # an upright side of a wall face may be a cut's slanting edge
                    k = (sg, o) if a == 0 else (o, sg); return base if k not in cut else list(CP[k][-1 if a == 0 else 0, 1:-1][::-1])
                if (((sg, 1) if a == 0 else (1, sg)) in cut): rgt = side(1, None)
                if (((sg, -1) if a == 0 else (-1, sg)) in cut): lft = side(-1, None)[::-1]
                loop = [*bot, *rgt, *top, *lft]
            L_ = [loop[0]]
            for q in loop[1:]:
                if np.linalg.norm(q - L_[-1]) > 1e-4: L_.append(q)
            if np.linalg.norm(L_[0] - L_[-1]) < 1e-4: L_.pop()
            H_ = []
            for k, h in enumerate(holes.get((a, sg), ())):
                hp, hm, ln = opening(a, sg, X(a, sg), h, r, seed + a * 3 + sg, big, lod, lambda P: uvf(P, a, sg)); H_.append(hp); m.add(hm)
                if rims is not None: rims[(a, sg, k)] = ln
            H_ += [h for k, h in extra if k == (a, sg)]
            A = np.array(L_)[:, [u, v]]
            if (hits or {}).get((a, sg)):
                ok = []
                for t in hits[(a, sg)]:
                    if min(line_dist(t[:2], h) for h in [A] + H_) > t[2] * 1.75 and all(np.hypot(t[0] - w[0], t[1] - w[1]) > 1.6 * (t[2] + w[2]) for w in ok): ok.append(t)
                hh, hm = strikes(a, sg, X(a, sg), ok, seed + 3 * a + sg, lod); H_ += hh; m.add(hm)
            Q, tr_ = triangulate(A, H_); bays = [tr_]
            for e, at in sm.items() if a == 2 and sg > 0 else ():
                for c in at:
                    old, bays = bays, []
                    for t in old: Q, t0, t1 = slice_tris(Q, t, e, c); bays += [t0, t1]
            P3 = np.zeros((len(Q), 3)); P3[:, a] = X(a, sg); P3[:, u] = Q[:, 0]; P3[:, v] = Q[:, 1]
            for t in bays:
                if len(t): t = np.asarray(t, np.int64); w, t = np.unique(t, return_inverse=True); uv, key = uvf(P3[w], a, sg); m.add(face_mesh(P3[w], t.reshape(-1, 3), ax_n(a, sg), uv, key))
    return m


def line_dist(p, poly):
    """distance of a point from a closed outline"""
    A = np.asarray(poly, float); B = np.roll(A, -1, 0); d = B - A; t = np.clip(((p - A) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1); return np.linalg.norm(A + d * t[:, None] - p, axis=1).min()


def opening(a, sg, x, h, r, seed, big, lod, uv, n=0.036):
    """the chipped rim of a hole in face (a, sg): -> (outline on the face, the arris strips, per side the line where the reveal starts: (along, depth))"""
    m = geo.Mesh(); u, v = [q for q in range(3) if q != a]; u0, v0, u1, v1 = h; C = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]; out = []; ln = []; I = np.eye(3)
    if lod >= 2 or r <= 0: return C, m, None
    for i in range(4):
        p, q = np.array(C[i], float), np.array(C[(i + 1) % 4], float); L = np.linalg.norm(q - p); d = (q - p) / L; nn = d[1] * I[u] - d[0] * I[v]; o = x * I[a] + p[0] * I[u] + p[1] * I[v]; d3 = d[0] * I[u] + d[1] * I[v]; sd = seed * 77 + i
        PA, PB, g = arris(L, chips(L, sd, int(L * n + .5), big, lod), lambda s: o + np.asarray(s)[:, None] * d3, nn, -sg * I[a], sg * I[a], -nn, r, uv, sd, mitre=True); m.add(g); out += [tuple(f) for f in PA[:-1][:, [u, v]]]; ln.append(np.stack([(PB - o) @ d3, np.abs(PB[:, a] - x)], 1))
    return out, m, ln


def bowl(a, sg, c, R, th, depth, inner, seed, lod=0):
    """a crater in face (a, sg) at c: rim radii R at the angles th; inner = [(share of the radius, how many points, share of the depth)]. Its triangles are laid through
    scattered points, so the floor breaks along planes and not in a fan. depth < 0: a heap instead. -> (hole, mesh)"""
    from scipy.spatial import Delaunay
    g = np.random.RandomState(seed); u, v = [q for q in range(3) if q != a]; c = np.asarray(c, float); D2, P, dp = [], [], []
    for t, r in zip(th, R): D2.append((np.cos(t), np.sin(t))); P.append((r * np.cos(t), r * np.sin(t))); dp.append(0.0)
    for k, n, f in inner:
        for t in np.linspace(0, 2 * np.pi, n, endpoint=False) + g.uniform(0, 6.28): t += g.uniform(-0.35, 0.35) * 6.28 / n; q = np.clip(k * g.uniform(0.86, 1.14), 0, 0.93); r = np.interp(t % (2 * np.pi), np.r_[th[-1] - 2 * np.pi, th, th[0] + 2 * np.pi], np.r_[R[-1], R, R[0]]); D2.append((q * np.cos(t), q * np.sin(t))); P.append((q * r * np.cos(t), q * r * np.sin(t))); dp.append(depth * f * g.uniform(0.74, 1.22))
    P, dp = np.array(P), np.array(dp); F = Delaunay(np.array(D2) * (1 + 1e-7 * g.rand(len(D2), 1))).simplices; V = np.zeros((len(P), 3)); V[:, a] = c[a] - sg * dp; V[:, u] = c[u] + P[:, 0]; V[:, v] = c[v] + P[:, 1]; n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, a] * sg; F[n < 0] = F[n < 0][:, ::-1]
    return [tuple(q) for q in V[:len(th)][:, [u, v]]], broken(V, F, 30, (seed * 7.7 % 60, seed * 3.3 % 60))


def rim_of(g, n, r, rough=0.16, stretch=1.0):
    """a ragged rim: angles and radii"""
    th = (np.arange(n) + g.uniform(-0.28, 0.28, n)) * 2 * np.pi / n + 0.1; p = g.uniform(0, 6.28, 3); R = r * (1 + 0.13 * np.sin(2 * th + p[0]) * stretch + 0.08 * np.sin(3 * th + p[1])) * g.uniform(1 - rough, 1 + rough, n); return th, R


def crater(a, sg, c, r, seed, lod, bars_=1):
    """a shell strike: -> (hole in the face, the bowl and the bars it laid bare): a steep ragged rim, a broken floor half as deep as it is wide across"""
    g = np.random.RandomState(seed); u, v = [q for q in range(3) if q != a]; c = np.asarray(c, float); th, R = rim_of(g, 18, r, 0.15); m = geo.Mesh()
    if lod: hole, b = bowl(a, sg, c, R[::2], th[::2], 0.46 * r, [(0.62, 4, 0.9)], seed)
    else: hole, b = bowl(a, sg, c, R, th, 0.48 * r, [(0.80, 11, 0.55), (0.52, 7, 0.88), (0.18, 3, 1.05)], seed)
    m.add(b); I = np.eye(3)
    if lod == 0:
        for k in range(bars_):                                        # one bar runs right through, a second was cut and is bent out of the hole
            ax, up = (I[u], I[v]) if k == 0 else (I[v], I[u]); o = c + up * r * g.uniform(0.12, 0.34) * (1 if k else -1) - sg * I[a] * 0.42 * r; q = r * 1.22
            m.add(rebar([o - ax * q, o - ax * q * 0.62 + sg * I[a] * 0.20 * r, o - ax * q * 0.2 + sg * I[a] * 0.22 * r + up * 0.07 * r, o + ax * q * 0.55 + sg * I[a] * 0.24 * r, o + ax * q] if k == 0 else [o - ax * q, o - ax * q * 0.6 + sg * I[a] * 0.12 * r, o - ax * q * 0.18 + sg * I[a] * 0.46 * r + up * 0.10 * r], 0.34, sides=5))
    return hole, m


def strikes(a, sg, x, spots, seed, lod):
    """rifle and machine-gun hits: small irregular chips out of the face, each its own shape: spots (u, v, r) -> ([hole], mesh). LOD1 keeps the large ones, shallow"""
    m = geo.Mesh(); H_ = []; u, v = [q for q in range(3) if q != a]
    for i, (pu, pv, r) in enumerate(spots):
        g = np.random.RandomState(seed * 101 + i); c = np.zeros(3); c[a], c[u], c[v] = x, pu, pv; n = 6 if r < 1.0 else (7 if r < 1.7 else 9); th, R = rim_of(g, n, r, 0.24, 1.7)
        if lod and (r < 1.7 or lod > 1): continue
        h, b = bowl(a, sg, c, R[::2] if lod else R, th[::2] if lod else th, r * g.uniform(0.26, 0.42), [(0.15, 1, 1.0)] if r < 1.0 or lod else ([(0.38, 2, 1.0)] if r < 1.7 else [(0.55, 4, 0.8), (0.1, 1, 1.1)]), seed * 31 + i); H_.append(h); m.add(b)
    return H_, m


# conc_uv: outside walls hang the picture from the roof (v = how far down), tops and undersides lie flat on the screed / the inside zone
def conc_uv(off=0.0, top=98.0, k=1.0, inside=False, flat='tv_screed'):
    def f(P, a, sg):
        if a == 2: return (P[:, :2] + [off, 0.37 * off], flat) if sg > 0 or flat != 'tv_screed' else (np.stack([P[:, 0] + off, 146.5 + P[:, 1] * 0.48], 1), 'tv_concrete')
        s = P[:, 1] if a == 0 else P[:, 0]; v = np.clip((top - P[:, 2]) * k, 0.1, 98.6); return np.stack([s * (1 if (a == 0) == (sg > 0) else -1) + off + 37 * a + 71 * (sg > 0), v if not inside else 99.3 + np.clip((top - P[:, 2]) * k, 0, 97) * 0.97], 1), 'tv_concrete'
    return f


def rebar(p, r=0.44, name='tb.bar', sides=3, cap=True): return named(pole(p, r, sides, 'bars', caps=(False, cap)), name, dens=0.8)


SH['bars'] = lambda c: bars(c)


def bars(ctx):
    """ribbed or plain reinforcing steel, long in the rain: flaky brown scale"""
    f, g = H.n3(ctx, 0.8, 4, 311), H.n3(ctx, 4.0, 3, 312); c = mix(mix(RUST_DK, RUST, f), RUST_LT, ss(0.55, 0.8, g) * 0.8); return dict(color=np.clip(c * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.9), metal=np.zeros(ctx.n), height=0.06 * g + 0.05 * (np.sin(ctx.S[:, 1] * 5.0) > 0.5))


# ---------------------------------------------------------------- river pier
PIER_BAYS, ROOF_BAYS, FLOOR_BAYS = ([], [-31.0, 47.4]), ([-37.0, 33.0], [-4.0]), ([-9.0], [3.0])          # the pours of the slabs: where one bay ends, x and y


def bay_uv(P, bays):
    """a slab's top poured in bays no longer than the screed's tile: each takes the picture turned and shifted its own way, so it is nowhere seen twice; the narrow piece between
    two bays is a pour joint of tv_concrete"""
    c = P[:, :2].mean(0); k = 0
    for e, at in enumerate(bays):
        for j in at:
            if np.abs(P[:, e] - j).max() < 0.6: return np.stack([P[:, 1 - e] + 60 + 3 * j, 24.75 + (P[:, e] - j)], 1), 'tv_concrete'
        k += int(np.searchsorted(at, c[e])) * (1 if e == 0 else len(bays[0]) + 1)
    x, y = P[:, 0], P[:, 1]; return np.stack([(x + 3, y + 40), (y + 17, 64 - x), (31 - x, 7 - y), (58 - y, x + 21), (x + 57, 23 - y), (y + 71, x + 88)][k % 6], 1), 'tv_screed'


def bridge_pier(lod=0, depth=280.0):
    """masonry river pier: rock-faced courses with a battered hull-shaped plan, cutwaters up- and downstream, a cast bearing shelf with one
    corner shot away to the bars, rocker bearings on a bed plate, a depth staff. The river stands 64 u under the shelf"""
    m = geo.Mesh(); A = m.add; q_ = lod >= 2; capuv = lambda P, a, sg: (bay_uv(P, PIER_BAYS) if sg > 0 else (np.stack([P[:, 0] + 40, 150 + P[:, 1] * 0.38], 1), 'tv_concrete')) if a == 2 else (np.stack([(P[:, 1] if a == 0 else P[:, 0]) + 60 * a + 95 * (sg > 0), 0.3 - P[:, 2]], 1), 'tv_concrete')
    hits = {(0, 1): [(-21, -12, 1.6), (-15.5, -15.5, 0.9), (-10.5, -13, 2.2), (-4, -17, 1.1), (57, -11.5, 1.9), (66, -16, 1.0)], (0, -1): [(82, -14, 2.3), (75, -11.5, 0.9), (77.5, -18, 0.7), (-31, -16, 1.3), (-60.5, -14, 1.8)], (1, -1): [(-19, -13, 1.8), (-12, -16.5, 0.9)], (1, 1): [(9, -11, 1.2), (15.5, -14.5, 2.0)]}
    A(cbox((-36, -112, -26), (36, 112, 0), capuv, 5, 1.0, 0.020, 5.5, lod=lod, cut={(1, -1): (22.0, 30.0, 9.0, 12.0)}, seams=PIER_BAYS, hits=hits))
    def plan(hx, hy, nose, k):                                         # half sides and a blunt nose at each end, anticlockwise from the +x side
        e = [(hx, -hy + nose), (hx, 0.0), (hx, hy - nose)]; c = [(hx * 0.52, hy - nose * 0.44), (hx * 0.12, hy - 0.4), (-hx * 0.12, hy - 0.4), (-hx * 0.52, hy - nose * 0.44)]; c = c if k == 0 else ([(hx * 0.1, hy), (-hx * 0.1, hy)] if k == 1 else [(0.0, hy)]); e = e if k < 2 else [e[0], e[2]]; return np.array(e + c + [(-x, -y) for x, y in e] + [(-x, -y) for x, y in c], float)
    zs = -26.0 - 14.0 * np.arange(17); k = min(lod, 2); last = None
    lev = list(range(7)) + [(7, 11), (11, 15), (15, 16)] if lod == 0 else [(0, 4), (4, 8), (8, 12), (12, 16)]            # courses one by one down to the river bed, then in lifts
    for j in lev:
        one = lod == 0 and not isinstance(j, tuple); j0 = j if one else j[0]; a, b = (zs[j], zs[j + 1]) if one else (zs[j[0]], zs[j[1]]); f = lambda z: np.interp(-z, [26, depth * 0.5, depth - 30], [0, 1, 2]); hx = lambda z: np.interp(f(z), [0, 1, 2], [22, 26.5, 31]); hy = lambda z: np.interp(f(z), [0, 1, 2], [98, 106, 114]); ps = []
        for z, sh in ((a, 0.34), (a - 1.1, 0.0), (b, 0.0)) if one else ((a, 0), (b, 0)): o = 0.33 * np.sin(j * 2.7) if one else 0.0; ps.append(np.c_[plan(hx(z) + o - sh, hy(z) + o - sh, hx(z) * 1.3, k), np.full(len(plan(1, 9, 1, k)), z)])
        if lod == 0: ps, last = ([last] if last is not None else []) + ps, ps[-1]                    # the little ledge between two courses
        P = np.stack(ps, 1); P = np.concatenate([P, P[:1]]); g = geo.surface(P, '~tv_ashlar', frame())
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, 0], axis=0), axis=1))]); L = L / L[-1] * 224 * 2; v0 = (j0 if j0 < 7 or j == (15, 16) else 4) * 14.0 if j != (15, 16) else 98.0; v = v0 + (a - P[0, :, 2]); v = np.clip(v, v0 + 0.05, None); g.T = np.stack(np.broadcast_arrays(L[:, None] / 224, v[None] / 112), -1).reshape(-1, 2)
        if (g.face_normals() * (g.V[g.F].mean(1) * [1, 1, 0])).sum() < 0: g.F = g.F[:, ::-1]
        A(g.recompute_normals(angle=30))
    A(cbox((-46, -128, -depth), (46, 128, -depth + 30), lambda P, a, sg: ((P[:, :2], 'tv_screed') if a == 2 else (np.stack([P[:, 1 - a] + 224, 70 - (P[:, 2] + depth - 30) * 1.0], 1), 'tv_ashlar')), 6, 1.2, 0.01, 3.0, skip=('-z',), lod=max(lod, 1)))
    # bearings: bed plate, ribbed shoe, rocker with its keeper, four holding-down bolts
    for s in (-1, 1):
        y = s * 88.0
        if q_: A(named(bevel_box(-14, y - 11, 0, 14, y + 11, 2.6, 0.2, 'rusty', skip=('-z',)), 'bp.far', dens=0.5)); continue
        A(named(bevel_box(-15, y - 12, -0.1, 15, y + 12, 1.3, 0.25, 'joint', skip=('-z',)), 'bp.bed', low=1.0)); A(named(bevel_box(-9, y - 6.5, 1.2, 9, y + 6.5, 2.4, 0.3, 'joint', skip=('-z',)), 'bp.shoe', low=1.0))
        if lod == 0:
            for g in (-1, 1): A(named(pole([(g * 5.0, y - 6.0, 2.9), (g * 5.0, y + 6.0, 2.9)], 1.5, 8, 'joint'), 'bp.rock', low=1.0)); A(named(bevel_box(g * 5 - 1.8, y - 8.2, 1.2, g * 5 + 1.8, y - 6.7, 3.6, 0.0, 'joint', skip=('-z',)), 'bp.keep')); A(named(bevel_box(g * 5 - 1.8, y + 6.7, 1.2, g * 5 + 1.8, y + 8.2, 3.6, 0.0, 'joint', skip=('-z',)), 'bp.keep'))
        for gx in (-12, 12):
            for gy in (-9.3, 9.3):
                if lod == 0: A(named(geo.lathe([(1.4, 0.9), (1.3, 2.5), (0.74, 2.6), (0.7, 4.4 if s < 0 else 3.7), (0, 4.5 if s < 0 else 3.8)], 5, 'joint').transform(None, (gx, y + gy, 0)), 'bp.bolt'))
    if lod < 2:                                                        # bars out of the broken corner, two mats, bent by the blast; LOD1 keeps every other one, three-sided
        r = np.random.RandomState(3)
        for z in (-4.2, -20.5):
            f = 1.0 if z > -10 else 0.45; sd = 4 if lod == 0 and f == 1 else 3
            for i, q in enumerate(np.linspace(2, 26, 5) * f):
                e = r.uniform(0.2, 1.0)
                if lod == 0 or (i % 2 == 0 and f == 1): A(rebar([(4 + 8 * f, -110 + q, z), (36 - (19 - q * .7) * f, -110 + q, z), (35.0 - 9 * (1 - e) * f, -110 + q - e, z - 1.2 * e), (35.4 - 7 * (1 - e) * f, -109.6 + q * .8, z - 5.5 * e)][::1 if lod == 0 and f == 1 else 3], sides=sd))
            for i, q in enumerate(np.linspace(3, 20, 4) * f):
                e = r.uniform(0.2, 1.0)
                if lod == 0 or (i % 2 == 1 and f == 1): A(rebar([(34 - q, -76, z - 0.9), (34 - q, -111.5 + (24 - q) * f, z - 0.9), (34 - q + e, -111 + 5 * (1 - e), z - 1.6 * e), (34.5 - q, -110.5 + 5 * (1 - e), z - 6 * e)][::1 if lod == 0 and f == 1 else 3], sides=sd))
        if lod == 0:
            for x, y in ((31.5, -86.5), (26.5, -93.0), (20.0, -101.5)): A(rebar([(x, y, -4.0), (x + 0.8, y - 0.6, -13.0), (x - 0.4, y, -21.5)], 0.33, 'tb.bar'))
    if lod < 3:                                                        # the staff is screwed to a baulk that takes up the batter, three straps hold both to cramps in the joints
        R = rot('z', -90) @ rot('x', 2.3); o = (22.75, 40.0, -0.4); A(plate([(-4, -78), (4, -78), (4, -28.5), (-4, -28.5)], 0, 0.45, 'staff', 'bp.staff', R, o, back=False, rim=lod == 0, flipu=True, dens=1.0))
        A(named(bevel_box(-3.0, -3.8, -79.0, 3.0, -0.30, -28.2, 0.35 if lod == 0 else 0.0, 'drift', skip=('-y',) if lod == 0 else ('-y', '+z', '-z')), 'bp.baulk', dens=0.5).transform(R, o))
        if lod == 0:
            for z in (-34.0, -53.5, -73.0):
                A(named(bevel_box(-4.75, 0.40, z - 0.9, 4.75, 0.72, z + 0.9, 0.08, 'rusty', skip=('-y',)), 'bp.strap', dens=0.8).transform(R, o))
                for g in (-1, 1): A(named(bevel_box(g * 4.35, -4.2, z - 0.84, g * 4.69, 0.45, z + 0.84, 0.0, 'rusty', skip=('-y', '+y')), 'bp.leg', dens=0.6).transform(R, o))
    if lod < 2:                                                      # drift caught across the nose that stands in the stream: one long branch wedged on the stone, smaller stuff behind it
        r = np.random.RandomState(14); br = [np.array(q, float) for q in ((-33, 98.5, -69.0), (-15, 103.6, -65.8), (1.5, 102.2, -62.6), (17, 101.6, -59.0), (31, 95.0, -55.5))]; dr = lambda q, rr: A(named(pole(q, 1.0, 4 if lod == 0 else 3, 'drift', rr=rr, caps=(lod == 0, lod == 0)), 'bp.drift', dens=0.7))
        dr(br if lod == 0 else br[::2], [1.9, 1.75, 1.5, 1.15, 0.45] if lod == 0 else [1.9, 1.5, 0.45])
        if lod == 0: dr([br[1], br[1] + [5, 3.5, 7.5], br[1] + [13, 3.0, 12.5]], [0.9, 0.6, 0.2]); dr([br[3], br[3] + [4, 4.0, -3.5], br[3] + [7.5, 8.5, -4.5]], [0.7, 0.45, 0.2])
        for i in range(5 if lod == 0 else 2):
            a = r.uniform(-24, 24); c = np.array([r.uniform(-6, 6), 101.9 + 0.75 * (i % 3), -66.5 + 1.15 * i]); d = np.array([np.cos(np.radians(a)), -0.18, np.sin(np.radians(a)) * 0.5]) * r.uniform(9, 17); q = r.uniform(0.5, 0.95); dr([c - d * [1, -1, 1], c + [0, 0.8, 0.5], c + d], [q * 0.8, q, q * 0.4])
    return K.fit0(m, lod, (-46, -128, -280), (46, 128, 4.5))


def staff(ctx):
    """enamelled depth staff: black E-marks every 2 u, figures every 10, chipped and silted"""
    x, y = ctx.S[:, 0], ctx.S[:, 1]; k = np.floor(y / 1.5).astype(int); b = (k % 2 == 0) & (x > 4.6) & (x < 7.3) | ((k % 10) < 5) & (x > 6.5) & (x < 7.3); im = STAFF; H0, W0 = im.shape; t = ctx.T; n = im[np.clip((t[:, 1] * H0).astype(int), 0, H0 - 1), np.clip((t[:, 0] * W0).astype(int), 0, W0 - 1)] > 0.5
    f, g = H.n3(ctx, 0.5, 4, 321), H.n3(ctx, 0.12, 4, 322); c = mix(c3(0.62, 0.61, 0.55), c3(0.07, 0.07, 0.07), (b | n).astype(float)); ch = ss(0.62, 0.72, f + 0.4 * ctx.edge); c = mix(c, RUST, ch); z = ctx.P[:, 2]; c = mix(c, c3(0.24, 0.215, 0.15), ss(-46, -62, z + 5 * (f - .5)) * 0.85); c = mix(c, c3(0.33, 0.27, 0.19), ss(0.45, 0.7, g) * 0.4)
    return dict(color=c * (0.7 + 0.3 * ctx.ao)[:, None], rough=0.45 + 0.4 * ch, metal=np.zeros(ctx.n), height=-0.04 * ch)


def _staff_img():
    from PIL import Image, ImageDraw
    im = Image.new('L', (128, 792), 0); d = ImageDraw.Draw(im); f = MG.font(['arialbd.ttf', 'DejaVuSans-Bold.ttf'], 52)
    for i in range(4): d.text((8, 792 - (i * 15 + 7.5) * 16 - 10), str(i + 1), fill=255, font=f)
    return np.asarray(im, np.float32)[::-1] / 255


STAFF = _staff_img()


def drift(ctx):
    """wood that has lain in the river: bark gone, silver and brown, silt dried in the checks, black where it is still wet"""
    S = ctx.S; q = ctx.P @ np.array([0.7, 0.5, 0.3]); f, g = H.n3(ctx, 0.35, 4, 321), H.n3(ctx, 2.2, 3, 322); fib = fbm(S[:, 0] * 3.2, S[:, 1] * 0.10, ctx.chart * 3.7, 3, seed=323); ck = ss(0.88, 0.97, ridged(S[:, 0] * 0.8, S[:, 1] * 0.03, ctx.chart * 1.9, 3, seed=324))
    c = mix(c3(0.235, 0.195, 0.150), c3(0.355, 0.335, 0.290), np.clip(0.45 + 0.9 * (f - .5) + 0.35 * fib, 0, 1)) * (0.9 + 0.2 * g)[:, None]; c = mix(c, c3(0.31, 0.262, 0.198), ss(0.55, 0.75, H.n3(ctx, 0.8, 3, 325)) * 0.5); c = mix(c, c3(0.075, 0.062, 0.05), ck * 0.8); wt = ss(-62, -68, ctx.P[:, 2] + 3 * (f - .5)); c = c * (1 - 0.45 * wt)[:, None]
    return dict(color=np.clip(c * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=0.88 - 0.35 * wt, metal=np.zeros(ctx.n), height=0.05 * fib - 0.10 * ck + 0.0 * q)


SH['staff'] = staff; SH['drift'] = drift


KIT.add('bridge_pier', bridge_pier, 4)


# ---------------------------------------------------------------- French blockhouse
def room(x, y, z0, z1, holes, seed, lod):
    """the inside faces of the four walls (x, y half sizes), each with its opening cut out: lime-washed zone of tv_concrete. LOD0 breaks the inner arrises of the openings:
    -> (mesh, {(axis, sign): inner line of each side of the opening})"""
    m = geo.Mesh(); rims = {}
    for a, sg, L, h in ((0, 1, y, holes[(0, 1)]), (0, -1, y, holes[(0, -1)]), (1, 1, x, holes[(1, 1)]), (1, -1, x, holes[(1, -1)])):
        o = 50.0 * a + 23 * sg + seed; X = (x if a == 0 else y) * sg; S = [-L, h[0], h[2], L]; n = np.zeros(3); n[a] = -sg
        if lod == 0:
            uv = lambda P: (np.stack([P[:, 1 - a] + o, 99.3 + (z1 - P[:, 2]) * 0.97], 1), 'tv_concrete'); hp, hm, rims[(a, sg)] = opening(a, -sg, X, h, CHAM, 61 + 7 * a + sg, 1.9, 0, uv, 0.024); m.add(hm); Q, t = triangulate([(-L, z0), (L, z0), (L, z1), (-L, z1)], [hp]); P = np.zeros((len(Q), 3)); P[:, a] = X; P[:, 1 - a] = Q[:, 0]; P[:, 2] = Q[:, 1]; m.add(face_mesh(P, t, n, *uv(P))); continue
        for i in range(3):
            for z_, z__ in ([(z0, z1)] if i != 1 else [(z0, h[1]), (h[3], z1)]):
                if z__ - z_ < 0.3: continue
                f = lambda s, z: (X, s, z) if a == 0 else (s, X, z); u = lambda s, z: (s + o, 99.3 + (z1 - z) * 0.97); q = [(S[i], z_), (S[i + 1], z_), (S[i + 1], z__), (S[i], z__)]; m.add(tquad(*[f(*p) for p in q], [u(*p) for p in q], 'tv_concrete', n))
    return m, rims


def reveal(a, sg, X, rects, off, near=None, far=None):
    """the sides of an opening: rects = [(depth into the wall, (u0, z0, u1, z1))] from outside in; a change of size between two entries at the
    same depth is a flat step. near / far: per side the chipped line (along, depth) where the first / last stretch begins / ends"""
    m = geo.Mesh(); P = lambda d, u, z: (X - sg * d, u, z) if a == 0 else (u, X - sg * d, z); nrm = np.zeros(3); nrm[a] = sg; last = len(rects) - 2
    for s, ((d0, r0), (d1, r1)) in enumerate(zip(rects[:-1], rects[1:])):
        c0 = [(r0[0], r0[1]), (r0[2], r0[1]), (r0[2], r0[3]), (r0[0], r0[3])]; c1 = [(r1[0], r1[1]), (r1[2], r1[1]), (r1[2], r1[3]), (r1[0], r1[3])]; mid = np.array([(r0[0] + r0[2]) / 2, (r0[1] + r0[3]) / 2]); step = abs(d1 - d0) < 1e-6
        for i in range(4):
            j = (i + 1) % 4; p, q = np.array(c0[i]), np.array(c0[j]); w = np.linalg.norm(q - p)
            if w < 0.05: continue
            e = (q - p) / w; nn = np.array([-e[1], e[0]]); nn = nn if nn @ (mid - (p + q) / 2) > 0 else -nn; v = 60.0 if i != 2 else 1.5
            if step:
                if abs((np.array(c1[i]) - c0[i]) @ nn) < 1e-6: continue
                dep = 4.0; m.add(tquad(P(d0, *c0[i]), P(d0, *c0[j]), P(d1, *c1[j]), P(d1, *c1[i]), [(off + 40 * i, v), (off + 40 * i + w, v), (off + 40 * i + w, v + dep), (off + 40 * i, v + dep)], 'tv_concrete', nrm)); continue
            A = near[i] if near and s == 0 else np.array([[0, d0], [w, d0]]); B = far[i] if far and s == last else np.array([[0, d1], [w, d1]]); Q, t = triangulate(np.concatenate([A, B[::-1]])); V = np.array([P(d, *(p + e * l)) for l, d in Q]); n3 = np.array([0, *nn]) if a == 0 else np.array([nn[0], 0, nn[1]]); m.add(face_mesh(V, t, n3, np.stack([Q[:, 0] + off + 40 * i, v + Q[:, 1]], 1), 'tv_concrete'))
    return m


def french_bunker(lod=0):
    """concrete post cast in place behind rough boards: stepped firing slits (the steps stop a ricochet) under cast visors, a steel door laid open
    against the wall, a free-standing blast wall, a slab roof whose shot-away corner shows both mats of bars. Every opening is the old one"""
    m = geo.Mesh(); A = m.add; F = {(0, 1): (-36.0, 56.0, 36.0, 72.0), (0, -1): (-29.0, 1.2, 29.0, 88.0), (1, 1): (-30.0, 56.0, 30.0, 72.0), (1, -1): (-30.0, 56.0, 30.0, 72.0)}; far = lod >= 2
    # floor slab and walls
    fuv = conc_uv(12.0, 93.0); A(cbox((-104, -89, -5), (104, 89, 1), lambda P, a, sg: bay_uv(P, FLOOR_BAYS) if a == 2 else fuv(P, a, sg), 11, 0.7, 0.007, 3.0, skip=('-z',), lod=lod, seams=FLOOR_BAYS if lod < 2 else None))
    step = {k: (h[0] - 4, h[1] - 4, h[2] + 4, h[3]) if k != (0, -1) else h for k, h in F.items()}; holes = {k: [step[k] if lod < 2 else F[k]] for k in F}; crat = []; rims = {}
    if not far:                                                     # shell strikes round the slits
        for a, sg, c, r, sd, nb in ((0, 1, (100, 58, 66), 7.5, 1, 2), (0, 1, (100, -53, 38), 5.0, 2, 1), (1, -1, (62, -85, 60), 6.2, 3, 1)): h, b = crater(a, sg, c, r, sd, lod, nb); crat.append(((a, sg), h)); A(b)
    # bullet strikes, every burst laid by hand: nothing repeats
    hits = {(0, 1): [(43, 50, 1.4), (47.5, 53.5, 0.8), (52, 51, 2.1), (57.5, 54.8, 0.9), (30, 46, 1.0), (22.5, 44.5, 1.9), (13, 42, 0.75), (-41, 66, 1.2), (-46.5, 71, 1.9), (-44, 60, 0.8), (-66, 57, 0.7), (-71, 49, 1.5), (-20, 84, 1.1), (-13, 87, 1.8), (-4, 85.5, 0.8), (68, 82, 1.0), (75, 30, 1.7), (-8, 20, 0.9)],
            (0, -1): [(-37, 70, 1.3), (-40.5, 77, 0.8), (-36.5, 41, 1.9), (-44, 37, 0.9), (-52, 39.5, 1.3), (-61, 33, 0.7), (76.5, 61, 1.5), (79.5, 52, 0.8), (-12, 92.5, 0.9)],
            (1, 1): [(-41, 62, 1.7), (-52, 66, 0.9), (-60, 74, 1.2), (44, 48, 0.8), (49, 43, 2.2), (55.5, 40, 1.0), (60, 34, 1.5), (68, 31.5, 0.7), (8, 46, 1.2), (-84, 40, 1.8), (-79, 36, 0.8)],
            (1, -1): [(39, 45, 1.6), (45, 49, 0.9), (-38, 52, 1.1), (-45, 63, 2.0), (-50, 59, 0.75), (-73, 70, 1.4), (84, 77, 1.0), (13, 40, 0.8), (18, 36, 1.7)]}
    A(cbox((-100, -85, -0.5), (100, 85, 98.4), conc_uv(0.0), 12, 1.1, 0.036, 4.4, skip=('-z', '+z'), holes=holes, lod=lod, extra=crat, rims=rims, hits=hits))
    g, inner = room(82, 67, 0.8, 98, F, 5.0, lod); A(g)
    for (a, sg), h in F.items():
        X = (100 if a == 0 else 85) * sg; s = step[(a, sg)]; r = CHAM if lod < 2 else 0.0; D = [(r, s), (5.5, s), (5.5, h), (18.0, h)] if (a, sg) != (0, -1) and lod < 2 else [(r, h), (18.0, h)]; A(reveal(a, sg, X, D, 30 * a + 17 * sg, rims.get((a, sg, 0)), [np.stack([l[:, 0], 18.0 - l[:, 1]], 1) for l in inner[(a, sg)]] if inner else None))
    # roof slab in three pours, its corner blown off
    ruv = lambda P, a, sg: (bay_uv(P, ROOF_BAYS) if sg > 0 else (np.stack([P[:, 0] + 110, 146.5 + P[:, 1] * 0.48], 1), 'tv_concrete')) if a == 2 else (np.stack([(P[:, 1] if a == 0 else P[:, 0]) + 130 * a + 60 * sg, 116.2 - P[:, 2]], 1), 'tv_concrete')
    A(cbox((-108, -93, 98), (108, 93, 116), ruv, 13, 1.4, 0.021, 4.4, lod=lod, cut={(1, -1): (27.0, 30.0, 11.0, 13.0)}, seams=ROOF_BAYS, hits={(0, 1): [(12, 106, 1.8), (20, 108, 0.9), (55, 104.5, 1.2)], (1, -1): [(-22, 107, 1.6), (-29, 105, 0.9)], (0, -1): [(48, 106, 1.3)]}))
    # visors, benches
    for lo, hi, sk, k in (((99.5, -43, 72), (107, 43, 79), '-x', 1), ((-37, 84.5, 72), (37, 92, 79), '-y', 2), ((-37, -92, 72), (37, -84.5, 79), '+y', 3)): A(cbox(lo, hi, lambda P, a, sg: (np.stack([P[:, 0] + P[:, 1] + 20 * k, 0.4 + (79 - P[:, 2]) if a != 2 else 2 + np.abs(P[:, 0 if k == 1 else 1] - (99.5 if k == 1 else 84.5 * (1 if k == 2 else -1))) * (1 if sg < 0 else 0.6)], 1), 'tv_concrete'), 20 + k, 0.7, 0.034, 4.5, skip=(sk,), lod=lod))
    if not far:
        for lo, hi, sk in (((66, -40, 0.5), (82.2, 40, 12), '+x'), ((-34, 51, 0.5), (34, 67.2, 12), '+y'), ((-34, -67.2, 0.5), (34, -51, 12), '-y')): A(cbox(lo, hi, lambda P, a, sg: (P[:, :2] + [50, 0], 'tv_screed') if a == 2 else (np.stack([P[:, 0] + P[:, 1], 180 - P[:, 2]], 1), 'tv_concrete'), 31, 0.8, 0.02, 2.5, skip=(sk, '-z'), lod=lod))
    # blast wall
    h, b = crater(0, -1, (-169, 14, 52), 6.5, 6, lod) if not far else (None, None); A(b)
    A(cbox((-169, -40, -4.0), (-155, 40, 84), conc_uv(90.0, 84.0, 98.5 / 84), 14, 1.2, 0.036, 4.7, skip=('-z',), lod=lod, extra=[((0, -1), h)] if h else (), hits={(0, -1): [(1, 57, 1.5), (-5, 54.5, 0.9), (-9.5, 57, 2.1), (-16, 60.5, 0.8), (-21, 59, 1.2), (24, 43, 1.0), (28, 39, 1.8), (-24, 30, 1.6), (3, 70, 0.7)], (0, 1): [(-22, 48, 1.1)], (1, -1): [(-162, 58, 1.3)]}))
    # door leaf laid back on the wall: plate on an angle frame, Z braces, loophole with its slide, hasp; strap hinges on pins set in the jamb
    A(plate([(29.6, 2), (73.6, 2), (73.6, 86), (29.6, 86)], 0, 0.7, 'door', 'fb.door', rot('z', 90), (-101.0, 0, 0), back=False, rim=not far, rv='door', dens=0.9, low=1.0))
    if not far:
        dq = lambda y0, z0, y1, z1, x0, x1, n_: A(named(bevel_box(-101.0 - x1, y0, z0, -101.0 - x0, y1, z1, 0.18 if lod == 0 else 0.0, 'door', skip=('+x',)), n_, dens=0.6, low=1.0))
        for z0, z1 in ((2.4, 5.4), (42.0, 45.0), (82.6, 85.6)): dq(30.0, z0, 73.2, z1, 0.66, 1.1, 'fb.rail%d' % z0)
        if lod == 0:
            for y0, y1 in ((30.0, 32.6), (70.6, 73.2)): dq(y0, 5.4, y1, 42.0, 0.66, 1.1, 'fb.stile'); dq(y0, 45.0, y1, 82.6, 0.66, 1.1, 'fb.stile')
            dq(48.0, 62.0, 58.0, 68.0, 0.66, 1.05, 'fb.slot'); dq(50.0, 63.6, 56.0, 66.4, 1.0, 1.3, 'fb.slide'); dq(66.0, 46.8, 72.4, 50.4, 1.0, 1.45, 'fb.hasp')
            for zh in (12.0, 72.0):
                A(named(pole([(-101.6, 29.6, zh - 1), (-101.6, 29.6, zh + 8)], 1.05, 8, 'joint'), 'fb.pin')); dq(30.4, zh + 1.6, 52.0, zh + 5.2, 1.0, 1.5, 'fb.strap')
                A(named(pole([(-101.5, -30.6, zh - 1), (-101.5, -30.6, zh + 5)], 0.8, 6, 'joint'), 'fb.pin2')); A(named(bevel_box(-102.3, -34.5, zh - 1.6, -99.6, -29.7, zh + 0.2, 0.15, 'joint', skip=('+x',)), 'fb.lug'))      # the second, narrow leaf was salvaged: its pins are left in the other jamb
    # date plaque cast proud of the wall beside the door
    A(named(bevel_box(-101.3, -74, 55, -99.5, -33, 68.5, 0.5 if lod == 0 else 0.0, 'plaque', skip=('+x',)), 'fb.plaque', hf=None, dens=1.3))
    # vent: a mortar collar that sheds water, stained by the pipe, flanged pipe and a coolie-hat cowl on three stays
    n = [12, 8, 5, 4][lod]
    if lod < 3: A(named(bevel_box(27, 17, 115.9, 53, 43, 117.6, 0.6, 'collar', skip=('-z',), taper=1.4).recompute_normals(angle=50), 'fb.collar', dens=0.62))
    A(named(geo.lathe([(7.0, 117.0), (7.0, 118.2), (4.2, 118.5), (4.0, 119.5), (4.0, 134.5)] if lod == 0 else [(4.2, 115.5), (4.0, 135.0)], n, 'rusty').transform(None, (40, 30, 0)), 'fb.vent', dens=0.6)); A(named(geo.lathe([(3.4, 133.5), (7.6, 134.6), (7.4, 135.3), (1.2, 139.0), (0, 139.0)] if lod < 2 else [(7.5, 134.6), (0, 139.0)], n, 'rusty').transform(None, (40, 30, 0)), 'fb.cowl', dens=0.6))
    if not far:                                                     # both mats of the roof's bars, bent by the hit; LOD1 keeps every other one
        r = np.random.RandomState(8)
        for z, f in ((112.6, 1.0), (101.6, 0.42)):
            sd = 5 if lod == 0 and f == 1 else 3
            for i, q in enumerate(np.linspace(2.5, 25, 5) * f):
                k = r.uniform(0, 1) ** 1.5; e = (27 - q) * f * r.uniform(0.6, 1.25); b = [(104 - 27 * f - 2, -91 + q * 1.05, z), (106 - 27 * f + e * 0.35, -91 + q, z - 0.3), (106 - 27 * f + e * 0.8, -91 + q - 2 * k, z + (4.5 * k - 1)), (106 - 27 * f + e * 1.15, -91 + q - 4 * k, z + 10 * k - 3)]
                if lod == 0 or i % 2 == 0: A(rebar(b if lod == 0 and f == 1 else (b[0], b[1], b[3]) if lod == 0 else b[::3], 0.46, 'fb.bar', sd))
            for i, q in enumerate(np.linspace(3, 22, 4) * f):
                k = r.uniform(0, 1) ** 1.5; e = (30 - q) * f * r.uniform(0.6, 1.2); b = [(105.5 - q, -88 + 28 * f, z - 1.0), (105.5 - q, -91 + 28 * f - e * 0.4, z - 1.2), (106 - q + 2 * k, -91 + 28 * f - e * 0.85, z - 2 - 3 * k), (106.5 - q + 3 * k, -91 + 28 * f - e * 1.1, z - 2.5 - (9 if f == 1 else 1.5) * k)]
                if lod == 0 or i % 2 == 1: A(rebar(b if lod == 0 and f == 1 else (b[0], b[1], b[3]) if lod == 0 else b[::3], 0.46, 'fb.bar', sd))
    A(debris(lod))
    return K.fit0(m, lod, (-169.0, -123.8, -5.0), (140.4, 93.0, 139.0))


def debris(lod):
    """what fell from the roof's corner: a spread of dust and grit, six lumps lying in it, crumbs"""
    m = geo.Mesh(); r = np.random.RandomState(17); L_ = ((131.0, -112.3, 8.6), (115.5, -106.5, 6.8), (124.5, -117.6, 4.8), (112.5, -117.0, 3.8), (126.5, -102.8, 3.3), (120.0, -112.2, 2.8))
    if lod < 2: th, R = rim_of(r, 16, 11.5, 0.2); h, b = bowl(2, 1, (121.5, -110.5, -0.15), R[::1 + lod], th[::1 + lod], -1.5, [(0.66, 6, 0.55), (0.25, 3, 1.0)] if lod == 0 else [(0.4, 2, 0.8)], 9); b.V[:, 0] = 121.5 + (b.V[:, 0] - 121.5) * 1.25; m.add(b.recompute_normals(angle=80))
    for k, (x, y, s) in enumerate(L_[:6 if lod < 3 else 3]):
        g = lump((x, y, 0.0), s, k, lod)
        if k in (0, 2): g.V += [140.4 - g.V[:, 0].max(), 0, 0] if k == 0 else [0, -123.8 - g.V[:, 1].min(), 0]                  # these two carry the old model's outline: nothing else may be scaled to reach it
        m.add(g)
    if lod == 0:
        for i in range(11): a = r.uniform(0, 6.28); q = r.uniform(0.55, 1.12); m.add(crumb((121.5 + 14.5 * q * np.cos(a), -110.5 + 10.5 * q * np.sin(a), 0.1), r.uniform(0.5, 1.25), r))
        m.add(rebar([(115.5, -106.5, 3.0), (117.5, -108.6, 7.6), (121.5, -111.4, 10.6), (126.0, -112.4, 11.4), (128.6, -112.6, 9.4), (129.2, -112.6, 3.0)], 0.46, 'fb.bar', 5)); m.add(rebar([(128, -110.5, 3), (125.4, -107, 7.8), (122.5, -101, 8.6)], 0.46, 'fb.bar', 5))
    return m


def crumb(c, s, r):
    """a chip the size of a fist: a skewed five-cornered stone"""
    a = np.arange(4) * 1.571 + r.uniform(-.4, .4, 4) + r.uniform(0, 6.28); P = np.concatenate([np.stack([np.cos(a) * r.uniform(.7, 1.2, 4), np.sin(a) * r.uniform(.6, 1.1, 4), r.uniform(-.25, .1, 4)], 1), [[r.uniform(-.3, .3), r.uniform(-.3, .3), r.uniform(.45, .8)]]]) * s + c; return broken(P, [[i, (i + 1) % 4, 4] for i in range(4)], 25, r.uniform(0, 60, 2))


def lump(c, s, seed, lod=0):
    """a lump of broken concrete lying as it fell: a slab of the old cast face on it, the sides fresh breaks, hollowed and ragged, corners knocked off. All LODs cut the same stone"""
    from scipy.spatial import HalfspaceIntersection
    g = np.random.RandomState(300 + seed); n = 5 + seed % 2; th = (np.arange(n) + g.uniform(-0.25, 0.25, n)) * 2 * np.pi / n; N = [(0, 0, 1.0), (0, 0, -1.0)]; D = [0.50, 0.50]
    for t in th: k = g.uniform(-0.38, 0.30); N.append((np.cos(t), np.sin(t), k)); D.append(g.uniform(0.62, 0.92))
    for i in range(3): t = g.uniform(0, 6.28); N.append((np.cos(t), np.sin(t), g.choice([-1, 1]) * g.uniform(0.7, 1.2))); D.append(g.uniform(0.80, 0.94))
    N = np.array(N, float); N /= np.linalg.norm(N, axis=1, keepdims=True); D = np.array(D); R = euler(g.uniform(0, 360), g.uniform(-17, 17) + (0, 78, 0, 205, -62, 0)[seed % 6], g.uniform(-17, 17)); k = len(N) if lod == 0 else 2 + n; N, D = N[:k], D[:k]; V = np.unique(np.round(HalfspaceIntersection(np.c_[N, -D], np.zeros(3)).intersections, 6), axis=0); m = geo.Mesh(); mid = {}; base = np.array(c, float) + [0, 0, -0.10 * s - (V * s @ R.T)[:, 2].min()]
    def half(i, j):                                                    # an edge is ragged: its middle sits a little inside, for both faces alike
        q = (min(i, j), max(i, j))
        if q not in mid: L = np.linalg.norm(V[i] - V[j]); w = g.uniform(0.35, 0.65); p = V[i] * w + V[j] * (1 - w); mid[q] = p * (1 - 0.10 * g.uniform(0.2, 1.0) * min(L, 1.0)) + g.normal(0, 0.02, 3)
        return mid[q]
    W = lambda P: np.asarray(P) * s @ R.T + base; P_, F_ = [], []
    for f in range(k):
        i = np.nonzero(np.abs(V @ N[f] - D[f]) < 1e-5)[0]
        if len(i) < 3: continue
        o = V[i].mean(0); a = np.cross(N[f], [0.3, 1, 0.1]); a /= np.linalg.norm(a); b = np.cross(N[f], a); i = i[np.argsort(np.arctan2((V[i] - o) @ b, (V[i] - o) @ a))]; w = R @ N[f]
        if w[2] < -0.75: continue                                    # it lies on that side
        ring = [V[j] for j in i] if lod or s < 3.0 else [p for q in range(len(i)) for p in (V[i[q]], half(i[q], i[(q + 1) % len(i)]))]
        if f == 0: Q = np.array(ring); m.add(face_mesh(W(Q), [[0, q, q + 1] for q in range(1, len(Q) - 1)] if lod or s < 3.0 else [[q, (q + 1) % len(Q), len(Q)] for q in range(len(Q))], w, Q[:, :2] * s + [30 + 23 * seed, 40.0], 'tv_concrete')) if lod or s < 3.0 else m.add(face_mesh(W([*Q, Q.mean(0)]), [[q, (q + 1) % len(Q), len(Q)] for q in range(len(Q))], w, np.array([*Q, Q.mean(0)])[:, :2] * s + [30 + 23 * seed, 40.0], 'tv_concrete')); continue
        b0 = len(P_); P_ += ring
        if lod or len(i) < 4: F_ += [[b0, b0 + q, b0 + q + 1] for q in range(1, len(ring) - 1)]
        else: P_.append(o * (1 - 0.13 * g.uniform(0.3, 1.2)) + (a * g.uniform(-.12, .12) + b * g.uniform(-.12, .12))); F_ += [[b0 + q, b0 + (q + 1) % len(ring), b0 + len(ring)] for q in range(len(ring))]
    P_, F_ = W(P_), np.array(F_); n = np.cross(P_[F_[:, 1]] - P_[F_[:, 0]], P_[F_[:, 2]] - P_[F_[:, 0]]); q = np.einsum('ij,ij->i', n, P_[F_].mean(1) - base) < 0; F_[q] = F_[q][:, ::-1]; m.add(broken(P_, F_, 26, (13.0 * seed, 7.0 * seed))); return m


RV['door'] = [(x, y, 0.55) for y in (1.9, 41.5, 82.1) for x in np.arange(3, 43, 5.5)] + [(x, y, 0.55) for x in (1.7, 42.3) for y in np.arange(8, 80, 6.0)]


def door(ctx):
    """the steel leaf: dull army green gone grey, rust where the water stands and runs: the foot, the rails' upper edges, hinges and rivets, long runs under them"""
    o = joint(ctx, c3(0.205, 0.210, 0.170), c3(0.268, 0.266, 0.218), 0.42); P = ctx.P; z = P[:, 2]; y = P[:, 1]; f, g, b = H.n3(ctx, 0.9, 4, 381), H.n3(ctx, 3.0, 3, 382), H.n3(ctx, 0.11, 4, 383); run = H.n3(ctx, 1.5, 4, 384, sz=0.035); lng = H.n3(ctx, 0.5, 3, 385, sz=0.02)
    foot = np.clip(1.15 - (z - 2) / 9.0, 0, 1.2); src = foot
    for zr, k, L in ((45.0, 0.55, 3.0), (82.6, 0.35, 3.0)): t = zr - 3.2 - z; src = np.maximum(src, k * np.exp(-np.clip(t, 0, 99) / (5 + 26 * lng)) * (t > -3.5))
    hinge = np.exp(-np.clip(y - 29, 0, 99) / 7.0) * np.maximum.reduce([np.exp(-np.clip(zh - z, 0, 99) / 14.0) * (z < zh + 7) for zh in (12.0, 72.0)]); src = np.maximum(src, 0.95 * hinge); R = src * (0.35 + 1.25 * run) + 0.35 * ctx.edge * f + 0.45 * ctx.cav * f + 0.30 * ss(0.62, 0.85, b)
    st = ss(0.22, 0.62, R + 0.25 * (f - .5)); sc = ss(0.52, 0.72, R + 0.45 * (f - .5) + 0.22 * (g - .5)); c = mix(o['color'], c3(0.262, 0.195, 0.135), st * 0.62); rc = mix(mix(RUST, RUST_LT, np.clip(1.3 * g - 0.2, 0, 1)), RUST_DK, np.clip(1.5 * f - 0.35, 0, 1) * 0.8); c = mix(c, rc * (0.75 + 0.25 * ctx.ao)[:, None], sc * 0.95)
    du = ss(0.50, 0.75, H.n3(ctx, 0.25, 4, 386)) * 0.22; c = mix(c, H.DUST * 0.72, np.clip(du + 0.35 * ss(12, 2, z), 0, 1) * (1 - 0.5 * sc)); o.update(color=np.clip(c, 0, 1), rough=np.clip(np.maximum(o['rough'], 0.62) + 0.22 * sc, 0, 1), height=o['height'] + 0.045 * sc * g); return o


def collar(ctx):
    """mortar round the vent pipe: rust washed off the pipe, a dark damp ring outside it, growth in the wet"""
    P = ctx.P; q = np.hypot(P[:, 0] - 40, P[:, 1] - 30); f, g, b = H.n3(ctx, 0.6, 4, 371), H.n3(ctx, 3.0, 3, 372), H.n3(ctx, 0.25, 4, 373); c = mix(c3(0.42, 0.405, 0.358), c3(0.315, 0.305, 0.268), f) * (0.92 + 0.14 * g)[:, None]; an = np.arctan2(P[:, 1] - 30, P[:, 0] - 40); w = fbm(np.cos(an) * 2.4, np.sin(an) * 2.4, 0 * q, 3, seed=374); rs = ss(10.5, 6.5, q + 5 * w) ; dm = ss(14.5, 9.5, q + 4 * w) * (1 - 0.6 * rs)
    c = mix(c, c * 0.55, dm * 0.75); c = mix(c, c3(0.27, 0.165, 0.10) * (0.8 + 0.4 * g)[:, None], rs * (0.35 + 0.5 * f)); c = mix(c, c3(0.175, 0.182, 0.118), ss(0.50, 0.70, b + 0.25 * dm - 0.3 * rs) * 0.6); ao = np.maximum(ctx.ao, 0.55); return dict(ao=ao, color=np.clip(c * (0.6 + 0.4 * ao)[:, None], 0, 1), rough=0.9 - 0.12 * dm, metal=np.zeros(ctx.n), height=0.07 * f + 0.05 * g)


SH.update(door=door, collar=collar)
H.STENCILS.update(pk=H.stencil_img(['P.K. 7', '1951'], 384, 128, color=(0.13, 0.125, 0.11)))


def plaque(ctx):
    """a tablet cast with the wall: sunk field, raised border, painted letters gone over once and fading"""
    c, z, m, f = H.c3(0.47, 0.455, 0.405), 0, H.n3(ctx, 0.25, 4, 331), H.n3(ctx, 2.0, 3, 332); W = np.array([[q['w'], q['h']] for q in ctx.chart_info])[ctx.chart]; S = ctx.S; e = np.minimum(np.minimum(S[:, 0], W[:, 0] - S[:, 0]), np.minimum(S[:, 1], W[:, 1] - S[:, 1])); big = W.min(1) > 5; fr = ss(2.3, 1.9, e) * big; col = mix(np.broadcast_to(c, (ctx.n, 3)), c3(0.36, 0.355, 0.32), m) * (0.92 + 0.14 * f)[:, None]; P = ctx.P; col = mix(col, c3(0.62, 0.60, 0.53), (1 - fr) * big * ss(0.62, 0.45, m) * 0.6)
    u, v = (-33 - P[:, 1]) / 41.0, (P[:, 2] - 55) / 13.5; im = H.STENCILS['pk']; h, w = im.shape[:2]; uu, vv = (u - 0.1) / 0.8, (v - 0.16) / 0.68; ok = (uu > 0) & (uu < 1) & (vv > 0) & (vv < 1) & big & (np.abs(ctx.N[:, 0]) > 0.7); px = im[np.clip(((1 - vv) * h).astype(int), 0, h - 1), np.clip((uu * w).astype(int), 0, w - 1)]; col = mix(col, px[:, :3], px[:, 3] * ok * ss(0.75, 0.5, m) * 0.9)
    st = ss(0.5, 0.8, H.n3(ctx, 0.5, 3, 333, sz=0.05)); col = mix(col, col * 0.45, st * 0.6); return dict(color=col * (0.65 + 0.35 * ctx.ao)[:, None], rough=np.full(ctx.n, 0.9), metal=np.zeros(ctx.n), height=0.45 * fr + 0.05 * f + 0.04 * m)


SH['plaque'] = plaque


KIT.add('french_bunker', french_bunker, 4)
# ---------------------------------------------------------------- checkpoint
BAGS = [((70, -98), 180.0, 96, 163), ((-78, 104), 90.0, 80, 164)]          # the two breastworks: centre, turn, length, seed (p_bridge.checkpoint)
HESS = ['hessian', 'hessian', 'hessian_b', 'hessian_c']                       # the game's own cloth the old bags used


def bag_wall(at, yaw, ln, seed, lod):
    """the old sandbag wall. LOD0 = the bags exactly as p_bridge.checkpoint has them (p_sandbag, the game's own cloth); LOD1 a pillow of ten faces for each bag, LOD2 a course
    as one roll with a dark undercut below it, LOD3 a block"""
    import p_sandbag
    w, h = p_sandbag.wall(length=ln, courses=8, lod=1, seed=seed, top=True); part = w.FP; m = geo.Mesh(); R = geo.rot('z', yaw); fr = []; key = lambda i: '~' + HESS[(i * 2654435761 >> 7) % 4]
    if lod == 0:
        for i, c in enumerate(w.charts): c['mat'] = key(i // 6)
        return w.transform(R, (*at, 0))
    for i, p in enumerate(w.parts): f = part == i; L = (w.V[np.unique(w.F[f])] - p['o']) @ p['R']; fr.append((p['R'], p['o'], L.min(0), L.max(0)))
    if lod == 1:
        for i, (Rp, o, lo, hi) in enumerate(fr):
            c, e = (lo + hi) / 2, (hi - lo) / 2; P = np.array([[x * e[0], y * e[1] * k * (0.96 if q < 0 else 0.76), q * e[2] * g] for x, k, g in ((-1, .86, .80), (1, .72, .66)) for y, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) + c; f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)][1:]
            for q in f:
                V = P[list(q)]; n = np.cross(V[1] - V[0], V[2] - V[0]); n = n if n @ (V.mean(0) - c) > 0 else -n; n /= np.linalg.norm(n); N = n * 0.42 + (V - c) / e / 1.5 * [0.7, 0.8, 0.8]; b = geo.Mesh(); b.V = V @ Rp.T + o; b.N = N / np.linalg.norm(N, axis=1, keepdims=True) @ Rp.T; a = np.linalg.norm(V[1] - V[0]), np.linalg.norm(V[3] - V[0]); b.T = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]); g = np.array([[0, 1, 2], [0, 2, 3]]); b.F = g if np.cross(V[1] - V[0], V[2] - V[0]) @ n > 0 else g[:, ::-1]
                b.charts = [dict(w=a[0], h=a[1], mat=key(i))]; b.FC = np.zeros(2, np.int64); b.parts = [frame()]; b.FP = np.zeros(2, np.int64); m.add(b)
        return m.transform(R, (*at, 0))
    C = 8 if lod == 2 else 1; lo, hi = w.bounds(); hh = hi[2] / 9.0
    for j in range(C):
        z0, z1 = (j * hh, (j + 1) * hh) if C > 1 else (0, 8 * hh); y0 = lo[1] + (1.4 if j % 2 else 0.4); y1 = hi[1] - 1.2 * j - (1.4 if j % 2 else 0.6); x0, x1 = -ln / 2 - 4 + 2 * (j % 2), ln / 2 + 4 - 3 * (j % 2)
        if C == 1: m.add(named(bevel_box(x0, y0, z0, x1, y1, z1, 0.0, key(j), skip=('-z',)), 'x')); continue
        zu = z0 + 0.34 * hh; u = 2.4; dk = '~hessian_c'
        for y, yi, g in ((y0, y0 + u, -1), (y1, y1 - u, 1)): m.add(cloth([(x0, yi, z0), (x1, yi, z0), (x1, y, zu), (x0, y, zu)], dk, (0, g, -0.5))); m.add(cloth([(x0, y, zu), (x1, y, zu), (x1, y, z1), (x0, y, z1)], key(j), (0, g, 0.35)))
        m.add(cloth([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], key(j), (0, 0, 1)))
        for x, xi, g in ((x0, x0 + 1.5, -1), (x1, x1 - 1.5, 1)): m.add(cloth([(xi, y0 + u, z0), (xi, y1 - u, z0), (x, y1, zu), (x, y0, zu)], dk, (g, 0, -0.5))); m.add(cloth([(x, y0, zu), (x, y1, zu), (x, y1, z1), (x, y0, z1)], key(j + 1), (g, 0, 0.35)))
    m.add(named(bevel_box(-ln / 2, lo[1], 8 * hh, ln / 2 + 4, lo[1] + 11, hi[2] - 0.4, 0.0, key(3), skip=('-z',)), 'x')); return m.transform(R, (*at, 0))


def cloth(P, key, n):
    """one far-LOD quad of sandbag cloth, shaded towards n"""
    s = geo.surface(np.array([[P[0], P[3]], [P[1], P[2]]], float), key, frame()); n = np.asarray(n, float) / np.linalg.norm(n); s.N = np.tile(n, (4, 1))
    if (s.face_normals() @ n).sum() < 0: s.F = s.F[:, ::-1]
    return s


def siding(a, b, out, z0, z1, holes, seed, lod, top=None):
    """weatherboards lapped down a wall between a and b (x, y), their backs seen from inside; holes [(s0, s1, z0, z1)] stay open; top(point) = the roof line"""
    m = geo.Mesh(); a, b, o = np.array(a, float), np.array(b, float), np.array([*out, 0.0]); L = np.linalg.norm(b - a); d = np.array([*((b - a) / L), 0]); p = np.array([*a, 0]); r = np.random.RandomState(seed); n = [11, 11, 1][min(lod, 2)]; e = (z1 - z0) / n
    for i in range(n):
        za, zb = z0 + i * e, z0 + (i + 1) * e; cut = [h for h in holes if h[2] < zb - 1.2 and h[3] > za + 1.2] if n > 1 else holes; S = [0.0] + [q for h in cut for q in h[:2]] + [L]; k = r.randint(NB); off = r.uniform(0, 160); w = 0.0 if n == 1 else 1.0; dz = r.uniform(-0.25, 0.25) if lod == 0 else 0
        for s0, s1 in zip(S[::2], S[1::2]):
            f = lambda s, z, h: p + d * s + o * h + [0, 0, min(z, top(p + d * s)) if top else z]; lap = 0.9 if n > 1 else 0.0; t = [(s0, za - lap + dz), (s1, za - lap + dz * 0.4), (s1, zb), (s0, zb)]; v0, v1 = pb(k, 0.3, 0.3 + e + lap) if n > 1 else (1.0, 1 + e * 0.75); uv = [(off + s0, v1), (off + s1, v1), (off + s1, v0), (off + s0, v0)]
            m.add(tquad(f(*t[0], 1.55), f(*t[1], 1.55), f(*t[2], 0.45), f(*t[3], 0.45), uv, 'tv_plank', o)); uv2 = [(q[0] + 31, q[1]) for q in uv]; i0, i1 = (s0, za), (s1, za)
            m.add(tquad(f(*i0, 0.1), f(*i1, 0.1), f(*t[2], 0.1), f(*t[3], 0.1), uv2, 'tv_plank', -o))
            if lod == 0 and za > 25:
                m.add(tquad(f(*t[0], 0.1), f(*t[1], 0.1), f(*t[1], 1.55), f(*t[0], 1.55), [(off + s0, v1 - .1), (off + s1, v1 - .1), (off + s1, v1 - 1), (off + s0, v1 - 1)], 'tv_plank', (0, 0, -1)))
        if n == 1:                                                    # far away: the wall as one picture, the opening left in it
            for h in holes:
                for za_, zb_ in ((z0, h[2]), (h[3], z1)):
                    if zb_ - za_ > 0.5:
                        for sg, hh in ((1, 1.2), (-1, 0.1)): m.add(tquad(*[p + d * s + o * hh + [0, 0, min(z, top(p + d * s)) if top else z] for s, z in ((h[0], za_), (h[1], za_), (h[1], zb_), (h[0], zb_))], [(h[0], (z1 - za_) * .75), (h[1], (z1 - za_) * .75), (h[1], (z1 - zb_) * .75), (h[0], (z1 - zb_) * .75)], 'tv_plank', o * sg))
    for h in holes:                                                     # the boards' cut ends in the sides of the opening
        for s0, g in ((h[0], 1), (h[1], -1)): q = [(h[2], 0.1), (h[2], 1.05), (h[3], 1.05), (h[3], 0.1)]; m.add(tquad(*[p + d * s0 + o * k + [0, 0, z] for z, k in q], [(z + 20, k + 3) for z, k in q], 'tv_plank', d * g))
    return m


def tin_roof(lod):
    """corrugated galvanised sheets lapped over four rafters, six points to a wave so the edge reads as a curve; from LOD2 on a closed slab as thick as sheet, waves and rafters
    together, or its edge falls between the pixels"""
    if lod >= 2:
        c = np.array([[x, y, 100.75 - 15 * t] for x, y, t in ((-46, 76, 0), (46, 76, 0), (46, 160, 1), (-46, 160, 1))]); b = c - [0, 0, 1.9]; m = geo.Mesh()
        for P, n, uv in ((c, (0, .17, 1), [(0, 0), (1, 0), (1, 1), (0, 1)]), (b, (0, -.17, -1), [(0, 0), (1, 0), (1, 1), (0, 1)]), *(([c[i], c[j], b[j], b[i]], n, uv) for i, j, n, uv in ((0, 1, (0, -1, 0), [(0, 0), (1, 0), (1, .03), (0, .03)]), (1, 2, (1, 0, 0), [(1, 0), (1, 1), (.97, 1), (.97, 0)]), (2, 3, (0, 1, 0), [(1, 1), (0, 1), (0, .97), (1, .97)]), (3, 0, (-1, 0, 0), [(0, 1), (0, 0), (.03, 0), (.03, 1)])))):
            q = tquad(*P, uv, 'tv_steel', n); q.T = np.array(uv, float); q.charts = [dict(w=92.0, h=85.0, mat='tin', name='cp.tin.0', dens=0.62)]; m.add(q)
        return m
    W = 23; n, a = (6 * W, 0.5) if lod == 0 else (2 * W, 0.44); x = np.linspace(-46, 46, n + 1); w = a * np.cos(np.arange(n + 1) * 2 * np.pi * W / n); lift = 0.32 * fbm(x * 0.07, 0.0 * x, 0 * x + 3.0, 2, seed=5); P = np.zeros((n + 1, 2, 3))
    for j, t in enumerate((0.0, 1.0)): P[:, j] = np.stack([x, np.full(n + 1, 76 + 84.2 * t), 100.75 - 15 * t + w + lift * (1 - 0.5 * t)], 1)
    m = geo.surface(P, 'tin', frame()); N = np.array([0, 15.0, 84.0]); m.F = m.F if (m.face_normals() @ N).sum() > 0 else m.F[:, ::-1]; m.recompute_normals(angle=100 if lod == 0 else 80); b = m.copy(); b.F = b.F[:, ::-1]; b.N = -b.N; b.V[:, 2] -= 0.10; m.add(b); named(m, 'cp.tin', dens=0.62); m.charts[1]['name'] = 'cp.tin.0'; return m


def board_sign(lo, hi, mat, name, a, st, lod, at=(0.06, 0.12, 0.94, 0.88), **kw):
    """a painted notice board, its text on the face that looks along -y (a = 1) or +x (a = 0)"""
    b = bevel_box(*lo, *hi, 0.2 if lod == 0 else 0.0, mat); n = np.zeros(3); n[a] = -1.0 if a == 1 else 1.0; T3 = b.V[b.F]; fn = b.face_normals(); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-9
    i = int(np.bincount(b.FC, (fn @ n > 0.99) * np.linalg.norm(b.face_normals(), axis=1)).argmax()); vc = np.zeros(len(b.V), np.int64); vc[b.F.ravel()] = np.repeat(b.FC, 3); q = vc == i; e = np.subtract(hi, lo); s = (b.V[q, 0] - lo[0]) / e[0] if a == 1 else (b.V[q, 1] - lo[1]) / e[1]
    b.T[q] = np.stack([s, (b.V[q, 2] - lo[2]) / e[2]], 1); b.charts[i].update(w=e[0] if a == 1 else e[1], h=e[2]); named(b, name, dens=0.7); b.charts[i].update(dens=1.3, st=[(st, at)], **kw); return b


def barrel(at, yaw, mat, name, lod, st=()):
    """55-gallon drum: rolled chimes, two rolling hoops, sunk head with its two bungs"""
    n = [24 if name != 'cp.dr0' else 16, 12, 7, 5][lod]; m = geo.Mesh(); pr = [(12.05, 0), (11.45, 1.35), (11.45, 10.4), (12.1, 11.2), (11.45, 12.0), (11.45, 21.6), (12.1, 22.4), (11.45, 23.2), (11.45, 32.65), (12.0, 33.3), (11.65, 34.0), (11.2, 33.1)] if lod == 0 else ([(11.9, 0), (11.5, 1.2), (11.5, 10.6), (12.0, 11.2), (11.5, 11.8), (11.5, 21.8), (12.0, 22.4), (11.5, 23.0), (11.5, 32.8), (11.9, 34.0), (11.2, 33.2)] if lod == 1 else [(11.8, 0), (11.8, 34.0)])
    s = geo.lathe(pr, n, mat); m.add(named(s, name, dens=0.62, st=st)); zt = pr[-1][1]; a = np.linspace(0, 2 * np.pi, n, endpoint=False); m.add(named(geo.disk((0, 0, zt), np.stack([pr[-1][0] * np.cos(a), pr[-1][0] * np.sin(a), np.full(n, zt)], 1), (0, 0, 1), mat), name + 'top', dens=0.62))
    if lod == 0:
        if name == 'cp.dr1':                                             # a dent from a bumper
            q = np.clip(1 - np.hypot((np.arctan2(m.V[:, 1], m.V[:, 0]) - 0.6) * 11, m.V[:, 2] - 17) / 9.5, 0, 1); m.V[:, :2] *= (1 - 0.10 * ss(0, 1, q))[:, None]; m.recompute_normals(angle=45)
        for x, y, r in ((7.6, 0, 1.6), (-7.4, 1.0, 0.95))[:1 if name == 'cp.dr0' else 2]: m.add(named(geo.lathe([(r, zt - 0.1), (r * 0.94, zt + 0.55), (0, zt + 0.66)], 6, 'steel').transform(None, (x, y, 0)), 'cp.bung'))
    return m.transform(rot('z', yaw), (*at, 0))


def stripes(ctx):
    """a barrier pole: hand-painted red and white bands every 18 u, scuffed to the wood where hands and trucks touch it"""
    v = ctx.S[:, 1]; k = np.floor((v + 0.6 * (H.n3(ctx, 0.4, 3, 351) - .5)) / 18.0) % 2; f, g = H.n3(ctx, 0.5, 4, 352), H.n3(ctx, 2.4, 3, 353); c = mix(c3(0.66, 0.64, 0.57), c3(0.355, 0.105, 0.080), k) * (0.88 + 0.2 * f)[:, None]; gr = fbm(ctx.S[:, 0] * 2.4, v * 0.08, 0 * v, 3, seed=354); w = ss(0.58, 0.68, f + 0.22 * gr + 0.25 * ctx.edge); c = mix(c, c3(0.34, 0.27, 0.195) * (0.9 + 0.2 * gr)[:, None], w); c = mix(c, c * 0.55, ss(0.5, 0.8, H.n3(ctx, 0.12, 3, 355)) * 0.5)
    return dict(color=np.clip(c * (0.65 + 0.35 * ctx.ao)[:, None], 0, 1), rough=0.6 + 0.3 * w, metal=np.zeros(ctx.n), height=0.03 * (1 - w) + 0.03 * gr)


H.STENCILS.update(chk=H.stencil_img(['CHECKPOINT 4', 'TRẠM KIỂM SOÁT'], 896, 256, color=(0.10, 0.095, 0.09)), halt=H.stencil_img(['HALT', 'DỪNG LẠI'], 384, 240, color=(0.62, 0.595, 0.52)), dr=H.stencil_img(['FLAMMABLE'], 320, 48, color=(0.70, 0.68, 0.60)))


def sign(ctx, base=c3(0.60, 0.585, 0.52), rim=c3(0.42, 0.10, 0.075)):
    """painted boards: brushed house paint gone chalky, a border, nail heads weeping rust"""
    W = np.array([[q['w'], q['h']] for q in ctx.chart_info])[ctx.chart]; S = ctx.S; f, g = H.n3(ctx, 0.3, 4, 361), H.n3(ctx, 2.0, 3, 362); e = np.minimum(np.minimum(S[:, 0], W[:, 0] - S[:, 0]), np.minimum(S[:, 1], W[:, 1] - S[:, 1])); c = np.broadcast_to(base, (ctx.n, 3)) * (0.86 + 0.22 * f)[:, None]; big = W.min(1) > 5; bw = K.cparam(ctx, 'bw', 0.5); c = mix(c, rim, ss(0.06, 0.0, np.abs(e - 2.6 * bw) - bw) * big * 0.9); c, _ = H.stencil(ctx, c, 0.95); bd = np.abs((S[:, 1] / W[:, 1] * 2) % 1.0 - 0.5) * W[:, 1] / 2; gap = ss(0.22, 0.06, W[:, 1] / 4 - bd) * big
    w = ss(0.66, 0.78, f + 0.22 * (g - .5) + 0.2 * ctx.edge); c = mix(c, c3(0.36, 0.29, 0.21) * (0.85 + 0.3 * g)[:, None], w); c = mix(c, c * 0.5, ss(0.52, 0.8, H.n3(ctx, 0.5, 3, 363, sz=0.05)) * 0.55); c = mix(c, H.DUST * 0.7, ss(0.45, 0.75, H.n3(ctx, 0.9, 4, 364)) * 0.35); c = c * (1 - 0.7 * gap)[:, None]
    for k in np.unique(ctx.chart):                                    # nails, their rust run down the paint
        for nx, ny, nr in RV.get(ctx.chart_info[k].get('rv'), ()): s = ctx.chart == k; q = np.hypot(S[s, 0] - nx, S[s, 1] - ny) / nr; dn = ny - S[s, 1]; rn = np.exp(-((S[s, 0] - nx + 0.08 * np.sin(dn * 3)) / (nr * 0.9)) ** 2 - np.clip(dn, 0, 9) / 1.7) * (dn > 0); c[s] = mix(c[s], c3(0.27, 0.165, 0.105), np.clip(rn * 0.8 + 0.7 * np.exp(-(q / 1.7) ** 2), 0, 1)); c[s] = mix(c[s], RUST_DK * 1.2, ss(1.05, 0.9, q))
    return dict(color=np.clip(c * (0.7 + 0.3 * ctx.ao)[:, None], 0, 1), rough=0.75 + 0.15 * w, metal=np.zeros(ctx.n), height=0.05 * f - 0.25 * gap - 0.03 * w)


RV['halt'] = [(6.9, 1.35, 0.24), (7.9, 8.3, 0.24)]; RV['chk'] = [(x, y, 0.3) for x in (7, 30, 53) for y in (3.2, 15.6)]
SH.update(tin=lambda c: tin_impl(c), stripe=stripes, sign=sign, halt=lambda c: sign(c, c3(0.345, 0.135, 0.108), c3(0.52, 0.49, 0.42)), od=lambda c: drum(c, c3(0.205, 0.210, 0.140), c3(0.275, 0.272, 0.192), 1.0), dred=lambda c: drum(c, c3(0.245, 0.128, 0.105), c3(0.320, 0.205, 0.168), 1.2), drust=lambda c: drum(c, c3(0.24, 0.19, 0.14), c3(0.30, 0.24, 0.18), 1.35), canvas=H.canvas, black=H.flat((0.06, 0.06, 0.058), 0.45), rope=H.rope, cement=lambda c: cement(c), glass=H.flat((0.30, 0.30, 0.25), 0.15), stool=H.wood_old, paper=H.flat((0.58, 0.55, 0.44), 0.9))


def tin_impl(ctx):
    S = ctx.S; big, mid, fine = H.n3(ctx, 0.05, 4, 341), H.n3(ctx, 0.3, 4, 342), H.n3(ctx, 1.8, 3, 343); u, v = ctx.T[:, 0] * 92, ctx.T[:, 1] * 85; lap = 11.5 - np.abs((u - 23) % 23.0 - 11.5); nail = np.hypot((u % 8.0) - 4, np.minimum(np.minimum(np.abs(v - 4), np.abs(v - 43)), np.abs(v - 81))); e = np.minimum(np.minimum(v, 85 - v), np.minimum(u, 92 - u)); run = fbm(u * 0.8, v * 0.045, 0 * u, 3, seed=344) * .5 + .5; ln = (lap < 0.22).astype(np.float32)
    R = 0.8 * ss(2.2, 0.2, lap) * (0.4 + mid) + 0.9 * ss(1.4, 0.2, nail) + 0.95 * ss(5.5, 0, e + 13 * (mid - .47) + 5 * (big - .5)) + 1.1 * ss(0.50, 0.8, 0.6 * big + 0.5 * mid) + 0.45 * ss(0.5, 0.8, run); s = ss(0.40, 0.75, R + 0.3 * (fine - .5)); c = mix(c3(0.40, 0.405, 0.39), c3(0.53, 0.53, 0.51), mid); c = mix(c, c3(0.36, 0.31, 0.255), np.clip(R, 0, 1) * 0.5); c = mix(c, mix(RUST, RUST_LT, fine), s * 0.92) * (1 - 0.4 * ln)[:, None]
    return dict(color=np.clip(c * (0.65 + 0.35 * ctx.ao)[:, None], 0, 1), rough=0.48 + 0.42 * s, metal=0.4 * (1 - s), height=0.25 * np.sqrt(np.clip(1 - (nail / 0.6) ** 2, 0, 1)) + 0.03 * s * fine - 0.12 * ln)


def drum(ctx, base, light, rusty):
    """a steel drum years outdoors: paint faded, rusted from the chimes and hoops, mud splashed up from the ground, scraped where it was rolled"""
    o = joint(ctx, base, light, rusty); z = ctx.P[:, 2]; c = o['color']; f = H.n3(ctx, 0.9, 4, 381); sc = ss(0.93, 0.98, ridged(ctx.S[:, 0] * 0.06, ctx.S[:, 1] * 0.7, 0 * z, 3, seed=382)) * ss(0.45, 0.7, H.n3(ctx, 0.1, 3, 383)); c = mix(c, light * 1.25, sc * 0.45); hp = np.exp(-(np.minimum(np.abs(z - 11.2), np.abs(z - 22.4)) / 0.6) ** 2) * (np.abs(ctx.N[:, 2]) < 0.8); c = mix(c, mix(RUST_DK, RUST_LT, f), hp * ss(0.35, 0.6, f) * 0.8)
    big = H.n3(ctx, 0.13, 5, 384); run = H.n3(ctx, 0.8, 3, 385, sz=0.05); top = np.abs(ctx.N[:, 2]) > 0.8; ch = np.exp(-np.minimum(z, np.abs(34 - z)) / 1.6); q = big + 0.10 * (f - .5) + 0.16 * ch + 0.05 * top + 0.05 * (rusty - 1); k = ss(0.585, 0.63, q); c = mix(c, c * 0.55, ss(0.45, 0.75, run) * 0.6 * ~top); c = mix(c, c3(0.31, 0.235, 0.165), ss(0.53, 0.60, q) * 0.5)
    c = mix(c, mix(mix(RUST, RUST_LT, f), RUST_DK, ss(0.62, 0.75, q) * 0.7), k * 0.95); dn = ss(0.55, 0.8, run) * ss(0.50, 0.60, q + 0.05) * ~top; c = mix(c, RUST, dn * 0.45); o['rough'] = np.clip(o['rough'] + 0.25 * k, 0, 1); o['height'] = o['height'] + 0.03 * k * f
    c, ro, d = H.weather_low(ctx, c, o['rough'], 11.0, 0.9); o.update(color=c, rough=ro); return o


def cement(ctx):
    f, g = H.n3(ctx, 0.5, 4, 371), H.n3(ctx, 3.0, 3, 372); c = mix(c3(0.44, 0.43, 0.385), c3(0.30, 0.295, 0.26), f) * (0.9 + 0.2 * g)[:, None]; return dict(color=c * (0.6 + 0.4 * ctx.ao)[:, None], rough=np.full(ctx.n, 0.92), metal=np.zeros(ctx.n), height=0.08 * f + 0.05 * g)


def checkpoint(lod=0):
    """a road post: weatherboard sentry box under tin, a counter to the road, the counterweighted barrier pole standing open, its rest post, a
    knife-rest dragged aside, drums, two sandbag breastworks. Everything stands where the old one had it"""
    m = geo.Mesh(); A = m.add; far = lod >= 2; r = np.random.RandomState(123)
    for k, (at, yaw, ln, sd) in enumerate(BAGS): A(bag_wall(at, yaw, ln, sd, lod))
    # sentry box: floor boards on bearers, corner posts, siding, trim
    if far: A(board((-38, 118, 1.5), (38, 118, 1.5), 68, 3.0, 1, 5, 0.0, under=False, lod=2))
    else:
        for i in range(5): y = 84 + 13.6 * (i + 0.5); A(board((-38 + r.uniform(-.3, .3), y, 1.5 + r.uniform(-.12, .12)), (38 + r.uniform(-.3, .3), y, 1.5 + r.uniform(-.12, .12)), 13.2, 3.0, i, r.uniform(0, 80), 0.35, under=False, lod=lod))
    rl = lambda p: 98.2 - (p[1] - 76) * 15 / 84.0
    for x in (-36, 36):
        for y in (86, 150):
            A(board((x, y, 0), (x, y, min(98.0, rl((0, y)) + 0.6)), 5.2, 5.2, (1 if x < 0 else 3), 20 + y, 0.45, up=(1, 0, 0), both=lod == 0, ends=False, lod=min(lod, 2)))
    A(siding((-36, 86), (36, 86), (0, -1), 3, 88, [(8, 64, 42, 76)], 5, lod)); A(siding((36, 150), (-36, 150), (0, 1), 3, 88, [], 6, lod, rl)); A(siding((-36, 150), (-36, 86), (-1, 0), 3, 88, [(20, 46, 44, 72)], 7, lod, rl)); A(siding((36, 86), (36, 150), (1, 0), 3, 88, [(14, 50, 3, 78)], 8, lod, rl))
    if not far:
        t = lambda a, b, w, h, k, up, e=True, u=False: A(board(a, b, w, h, k, 11.0 * k + a[0], 0.25, up=up, under=u, ends=lod == 0 and e, both=False, lod=lod))
        for x in (-29.4, 29.4): t((x, 84.0, 40.4), (x, 84.0, 77.6), 3.0, 1.2, 2, (0, -1, 0), False)
        t((-31, 83.86, 77.4), (31, 83.86, 77.4), 3.0, 1.2, 3, (0, -1, 0), u=True)
        for y in (98.6, 137.4): t((38.0, y, 3), (38.0, y, 79.6), 3.0, 1.2, 1, (1, 0, 0), False)
        t((38.14, 97, 79.4), (38.14, 139, 79.4), 3.0, 1.2, 4, (1, 0, 0), u=True)
        for y in (102.6, 131.4): t((-38.0, y, 42.5), (-38.0, y, 73.5), 2.8, 1.2, 2, (-1, 0, 0), False)
        for z in (42.35, 73.65): t((-38.14, 101, z), (-38.14, 133, z), 2.8, 1.2, 0, (-1, 0, 0), u=True)
        for y, x, z0, z1 in ((150, -12, 3, 84), (150, 12, 3, 84), (86, -30, 3, 88), (86, 30, 3, 88), (86, 0, 3, 41)): t((x, y + (1.2 if y < 100 else -1.2), z0), (x, y + (1.2 if y < 100 else -1.2), z1), 3.4, 2.3, 3, (0, 1 if y < 100 else -1, 0), False)      # studs inside
        for x in (-40, -13, 13, 40): t((x, 77.5, 97.95), (x, 158.5, 97.95 - 81 * 15 / 84.0), 2.6, 3.4, 2, (0, 0, 1), u=True)                 # under the wave valleys
    A(board((-36, 88, 41.5), (36, 88, 41.5), 8.0, 3.0, 4, 44, 0.4, both=lod == 0, lod=min(lod, 2)))
    A(tin_roof(lod))
    A(board_sign((-30, 81.9, 78.3), (30, 83.5, 97.0), 'sign', 'cp.sign', 1, 'chk', lod, rv='chk'))
    # barrier: posts, pin, pole, weight box, rope; rest post with its yoke and a notice
    for g in (-5, 5): A(board((g, 73, 0), (g, 73, 52), 4.0, 6.0, 0 if g < 0 else 2, 30, 0.45, up=(0, 1, 0), both=lod == 0, lod=min(lod, 2), one=1))
    piv = np.array([0, 73, 44.0]); d = np.array([0, -np.cos(np.radians(55)), np.sin(np.radians(55))]); n = [12, 8, 5, 4][lod]; A(named(pole([piv - d * 13, piv + d * 60, piv + d * 150], 2.6, n, 'stripe', rr=[3.0, 2.7, 2.1], caps=(False, lod < 2)), 'cp.pole', dens=0.85)); Rd = geo.look_frame(d)
    if not far:
        A(named(pole([(-8.6, 73, 44), (8.6, 73, 44)], 1.0, 8 if lod == 0 else 5, 'steel'), 'cp.pin'))
        if lod == 0:
            for g in (-1, 1): A(named(geo.lathe([(2.0, 0), (1.8, 0.5), (0, 0.6)], 6, 'steel').transform(rot('y', 90 * g), (g * 7.0, 73, 44)), 'cp.wash'))
            for q_ in (-6, 6): A(named(geo.tube([piv + d * (q_ - 1.1), piv + d * (q_ + 1.1)], 3.15, sides=10, mat='steel', caps=False), 'cp.band'))
    # its weight: a steel box of concrete slung from the butt in two straps; behind the wall, under the counter, two crates stand on the floor
    A(named(bevel_box(-7.5, 76.6, 9.0, 7.5, 84.0, 24.0, 0.4 if lod == 0 else 0.0, 'od'), 'cp.wbox', dens=0.8))
    if lod == 0:
        A(named(bevel_box(-6.6, 77.4, 23.6, 6.6, 83.2, 24.7, 0.0, 'cement', skip=('-z',)), 'cp.wfill'))
        for x in (-4.4, 4.4): A(named(bevel_box(x - 0.9, 76.3, 8.7, x + 0.9, 84.3, 24.2, 0.0, 'steel', skip=('+z',)), 'cp.wstrap')); A(named(pole([(x, 80.3, 24.0), (x * 0.55, 80.2, 29.0), (x * 0.2, 80.0, 33.5)], 0.42, 4, 'steel', caps=(False, False)), 'cp.wsling'))
    if not far:
        for z, x0, k in ((3.0, -9.5, 0), (15.6, -8.0, 2)):
            for j in range(2):
                za = z + 6.15 * j
                for y in (88.9, 101.1): A(board((x0, y, za + 3.1), (x0 + 18, y, za + 3.1), 5.9, 0.9, k + j, 31.0 * k + 9 * j + y, 0.2, up=(0, -1 if y < 95 else 1, 0), under=False, ends=False, lod=1))
                for x in (x0 + 0.4, x0 + 17.6): A(board((x, 89.4, za + 3.1), (x, 100.6, za + 3.1), 5.9, 0.9, k + j + 1, 47.0 * k + x, 0.2, up=(-1 if x < 0 else 1, 0, 0), under=False, ends=False, lod=1))
            for y in (91.9, 98.1): A(board((x0 - 0.3, y, z + 12.4), (x0 + 18.3, y, z + 12.4), 6.0, 0.8, k + 3, 60.0 + y, 0.2, under=False, lod=1))
    if lod < 3:
        e = piv + d * 148; t = np.linspace(0, 1, 7 if lod == 0 else 3); A(named(pole(np.stack([3 * t ** 2, e[1] + 6.6 * t + 1.2 * np.sin(5 * t), e[2] - 0.5 - 91 * t], 1), 0.5, 4 if lod == 0 else 3, 'rope', caps=(False, False)), 'cp.rope'))
        if lod == 0: A(named(geo.lathe([(0, -2.2), (1.35, -0.6), (0.5, 1.3)], 6, 'rope').transform(None, (3, e[1] + 6.6 - 1.15, e[2] - 91.5)), 'cp.knot')); A(K.lashing(e, d, 2.2, 4, 1.0, 'rope', name='cp.lash'))
    A(board((0, -73, 0), (0, -73, 46), 5.0, 6.0, 3, 60, 0.45, up=(0, 1, 0), both=lod == 0, lod=min(lod, 2), one=1))
    for g in (-1, 1): A(board((g * 3.75, -73, 36 if lod == 0 else 44), (g * 3.75, -73, 54), 2.4, 6.0, 1, 90, 0.35, up=(0, 1, 0), both=lod == 0, lod=min(lod, 2)))
    if lod < 3: A(board_sign((2.42, -80.5, 25.4), (3.2, -65.5, 34.9), 'halt', 'cp.halt', 0, 'halt', lod, (0.13, 0.12, 0.87, 0.88), rv='halt', bw=0.26))
    # counter: field telephone in its case, handset across it; stool; lantern; duty sheet
    if not far:
        A(named(bevel_box(-23.5, 86.4, 43.0, -11, 92.4, 49.0, 0.5 if lod == 0 else 0.0, 'canvas', skip=('-z',)), 'cp.tel', dens=1.1)); A(named(geo.lathe([(0.8, 3), (1.0, 14.6), (6.3, 14.8), (6.6, 15.9), (6.2, 16.5), (0, 16.5)] if lod == 0 else [(5.0, 14.6), (6.5, 15.4), (0, 16.4)], 12 if lod == 0 else 7, 'stool').transform(None, (10, 120, 3)), 'cp.seat', dens=0.5))
        for k in range(3): a = 2.1 * k + 0.4; A(named(pole([(10 + 6.2 * np.cos(a), 120 + 6.2 * np.sin(a), 3), (10 + 2.6 * np.cos(a), 120 + 2.6 * np.sin(a), 18)], 0.85, 6 if lod == 0 else 4, 'stool', caps=(False, False)), 'cp.leg'))
        if lod == 0:
            A(named(pole([(-22, 89.2, 50.6), (-20.6, 89.2, 51.0), (-14, 89.2, 51.0), (-12.6, 89.2, 50.6)], 0.62, 7, 'black'), 'cp.hand'))
            for x in (-22.0, -12.6): A(named(geo.lathe([(1.15, 0), (1.35, 1.0), (0.6, 1.9)], 7, 'black').transform(None, (x, 89.2, 49.0)), 'cp.cup'))
            A(named(geo.tube([(-22, 89.6, 50.1), (-22.2, 91.4, 49.9), (-22.4, 92.75, 48.8), (-22.2, 93.2, 46.6), (-21.3, 93.3, 44.7), (-20.0, 93.1, 44.1), (-19.1, 92.7, 45.0), (-18.8, 92.3, 46.4)], 0.2, sides=3, mat='black', caps=False), 'cp.cord'))                       # handset cord, then the field wire: along the shelf, up the corner post and out under the eave
            A(named(geo.tube([(-23.2, 88.6, 46.6), (-25.4, 88.8, 43.4), (-31.8, 89.8, 43.3), (-33.0, 89.0, 45.5), (-33.1, 88.9, 72.0), (-33.0, 88.8, 93.6), (-34.5, 83.2, 95.2), (-37.6, 80.6, 95.9), (-37.6, 77.8, 97.2)], 0.13, sides=3, mat='black', caps=False), 'cp.line'))
            A(named(pole([(-11, 88, 46), (-9.6, 88, 46), (-9.6, 88, 44.4), (-8.6, 88, 44.4)], 0.3, 4, 'steel'), 'cp.crank')); A(named(bevel_box(-4, 86.6, 43.0, 6, 92.0, 43.5, 0.0, 'paper', skip=('-z',)), 'cp.log'))
            L_ = (13, 118, 0); A(named(geo.lathe([(2.4, 77.0), (2.6, 78.6), (1.4, 79.4)], 8, 'dred').transform(None, L_), 'cp.lan0')); A(named(geo.lathe([(1.4, 79.4), (1.95, 80.8), (1.3, 82.6)], 8, 'glass').transform(None, L_), 'cp.lan1')); A(named(geo.lathe([(1.9, 82.6), (0.9, 84.4), (0, 84.6)], 8, 'dred').transform(None, L_), 'cp.lan2')); A(named(pole([(13, 118, 84.4), (13, 118, 89.4)], 0.12, 3, 'steel', caps=(False, False)), 'cp.lanw')); [A(named(pole([(13 + g * 1.9, 118, 78.4), (13 + g * 2.5, 118, 81), (13 + g * 1.2, 118, 84)], 0.16, 4, 'steel', caps=(False, False)), 'cp.lanh')) for g in (-1, 1)]
    # knife-rest: two crossed frames on a beam, wire wound round it
    kr = geo.Mesh(); T_ = lambda a, b, w, h, k, up: kr.add(board(a, b, w, h, k, 17.0 * k, 0.4, up=up, both=lod == 0, ends=lod < 2, lod=min(lod, 2)))
    for x in (-44, 44):
        for a in (-40, 40): u = geo.rot('x', a) @ np.array([0, 0, 1.0]); xx = x + (2.05 if a > 0 else -2.05); c = np.array([xx, 0, 21.0]); T_(c - u * 31, c + u * 31, 4.0, 4.0, 1 if a > 0 else 4, (1, 0, 0))
    T_((-52, 0, 23 + 3.3), (52, 0, 23 + 3.3), 5.0, 5.0, 2, (0, 0, 1))
    if lod < 3:
        W_ = coil(lod); kr.add(named(geo.tube(W_, [0.16, 0.24, 0.36][lod], sides=3, mat='steel', caps=False), 'cp.wire', dens=0.35))
        if lod == 0:
            for i in range(9, len(W_) - 10, 4): kr.add(barb(W_[i] * 0.4 + W_[i + 1] * 0.6, W_[i + 1] - W_[i], i))
            for i in (6, len(W_) - 7): p = W_[i]; kr.add(named(geo.tube([p + [-.5, 0, -.6], p + [0, 0, .28], p + [.5, 0, -.6]], 0.12, sides=3, mat='steel', caps=False), 'cp.staple'))
    Rk = geo.rot('z', 24); A(kr.transform(Rk, (-68.1, -111.1, 0.12)))                     # (-70, -112) less the hair the thicker timbers stick out, so the rest of the post is not scaled
    for k, (x, y, mat, st) in enumerate(((52, 82, 'drust', ()), (-56, -76, 'od', (('dr', (0.11, 0.415, 0.39, 0.49)),)), (-80, -74, 'dred', ()))): A(barrel((x, y), (20, -14, 100)[k], mat, 'cp.dr%d' % k, lod, st))
    return K.fit0(m, lod, (-120.6, -150.1, -3.9), (123.4, 160.2, 168.1))


def coil(lod):
    """the wire of the knife-rest: made fast with two turns round the beam at each end, stretched out between them in four uneven loops"""
    n = [20, 9, 5][lod]; T = 4; a = np.linspace(0, 2 * np.pi * T, n * T + 1); t = a / a[-1]; g = np.random.RandomState(12); k = np.interp(a, np.arange(0, 2 * np.pi * T + 2, 2.2), g.uniform(-1, 1, len(np.arange(0, 2 * np.pi * T + 2, 2.2)))); r = np.minimum(1, np.sin(np.pi * np.clip(t, 0.03, 0.97)) * 3.2); x = -38 + 76 * t + 3.6 * np.sin(a * 0.5 + 1) * r + 1.4 * k
    P = np.stack([x, (14.0 + 1.9 * k) * r * np.sin(a), 26.3 + (11.8 + 1.7 * np.roll(k, 5)) * r * np.cos(a) + (1 - r) * 0.0], 1)
    if lod: return P
    h = 2.72; c = np.array([(h, h), (-h, h), (-h, -h), (h, -h)]); w0 = np.array([(-45.4 + 0.42 * i, *(c[(i + 1) % 4] + [0, 26.3])) for i in range(9)]); w1 = np.array([(41.8 + 0.42 * i, *(c[(3 - i) % 4] + [0, 26.3])) for i in range(9)]); return np.concatenate([w0, P[2:-2], w1])


def barb(c, d, i):
    """one barb: its two cut ends stand off the wire, each barb at another angle"""
    d = d / np.linalg.norm(d); a = np.cross(d, [0.3, 0.2, 1.0]); a /= np.linalg.norm(a); b = np.cross(d, a); m = geo.Mesh(); t = i * 1.3; u, v = a * np.cos(t) + b * np.sin(t), b * np.cos(t) - a * np.sin(t); m.add(geo.tube([c - u * 0.9 + d * 0.25, c + (u * 0.8 + v * 0.4) - d * 0.2], 0.10, sides=3, mat='steel', caps=False)); named(m, 'cp.barb')
    for c_ in m.charts: c_['name'] = 'cp.barb.0'
    return m


KIT.add('checkpoint', checkpoint, 4)
KIT.add('truss_span', truss_span, 4)
THR = {None: [0, 60, 130, 280], 'truss_span': [0, 70, 150, 320], 'checkpoint': [0, 75, 150, 300], 'french_bunker': [0, 75, 150, 300], 'bridge_pier': [0, 75, 150, 300]}


def specs(old): return KIT.specs(old, THR)


if __name__ == '__main__':
    import sys
    from PIL import Image
    for k in sys.argv[2:]:
        o = globals()[k + '_sheet'](); n = K.bake.height_to_normal(o['height'], o['d'], o.get('strength', 1)); L = np.array([-.5, .6, .62]); lit = np.clip(n @ (L / np.linalg.norm(L)), 0, 1)[..., None] * 1.25 + 0.25; c = o['color'].copy()
        if 'alpha' in o: c[o['alpha'] < .5] = (0.2, 0.3, 0.5)
        Image.fromarray((np.clip(c * lit, 0, 1) * 255).astype(np.uint8)).save('%s/tile_%s.png' % (sys.argv[1], k))
