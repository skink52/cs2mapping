"""The aircraft's engines, wind and dive, and what comes down: heavy shells and mortar bombs. AI-generated (Claude) for skink52.
Pure synthesis (24 Dec 2026), called by tools/sounds.py build(); every loop is periodic by construction (whole cycles, filters in the frequency
domain, grains placed with wrap-around), so there is no join to hear.

Why new: the old engine loop was cut from a recording. It held a click 2.75 s in and another at its join, over an engine with nothing above 2 kHz to
hide them: two ticks every four seconds. The old whistle was a falling tone, and played an octave up besides (see sounds.py ev3d, pitch_random).
Checked against CS2's own sounds/ambient/cbble/biplane_01..03 (real biplanes passing): a comb on the firing rate, 73 to 86 Hz, the upper bands
beating at that rate, most of the energy between 80 and 800 Hz.

  engine('t')    Fokker Dr.I: nine-cylinder rotary, 1200 a minute = 90 firings a second, open exhaust behind the cowling; two-blade airscrew 40 Hz
  engine('ct')   SPAD VII: Hispano-Suiza V8, 1500 a minute = 100 firings a second, two banks, harder and brighter; airscrew 50 Hz
  engine(.., far=True)   the same engine from the ground: the top end gone, a slow flutter from the air between
  idle('t')      throttle shut: the pilot's blip switch, the rotary cut and caught again
  idle('ct')     throttle shut: the V8 lumpy on its idle jets, popping
  wind()         the slipstream and the flying wires
  dive()         3 s: rush and howling wires over a racing engine
  shell_in(v)    2.25 s: a heavy shell coming in: rushing, tearing air, rising as 1/distance, cut off by the burst
  bomb_in(v)     1.35 s: a mortar bomb coming down: a soft flutter, no tone
"""
import numpy as np
from scipy import signal

SR = 44100
SHELL_LEAD = 2.25      # seconds before the burst the script starts them (CONFIG.INCOMING; the check in sounds.py compares)
BOMB_LEAD = 1.35
TAILROOM = 0.05        # the file runs this much into the burst, fading, so no gap opens between them


def unit(x): return x / (np.std(x) + 1e-12)


def cfilt(x, gain):
    """filter a loop in the frequency domain: gain(f), zero phase, stays periodic"""
    return np.fft.irfft(np.fft.rfft(x) * gain(np.fft.rfftfreq(len(x), 1.0 / SR)), len(x))


def lp_g(f0, n=2): return lambda f: 1.0 / np.sqrt(1 + (f / f0) ** (2 * n))
def hp_g(f0, n=2): return lambda f: 1.0 / np.sqrt(1 + (f0 / np.maximum(f, 1e-3)) ** (2 * n))
def bp_g(a, b, n=2): return lambda f: hp_g(a, n)(f) * lp_g(b, n)(f)
def bell(f0, q, db): return lambda f: 1 + (10 ** (db / 20.0) - 1) / (1 + (q * (np.maximum(f, 1e-3) / f0 - f0 / np.maximum(f, 1e-3))) ** 2)


def pnoise(rng, n, gain):
    """noise with spectrum gain(f), periodic over n samples, unit level"""
    return unit(np.fft.irfft(np.fft.rfft(rng.normal(0, 1, n)) * gain(np.fft.rfftfreq(n, 1.0 / SR)), n))


def slow(rng, n, lo, hi):
    """a slow periodic wander, unit level: only whole cycles over the loop between lo and hi Hz"""
    L = n / SR; t = np.arange(n) / SR; x = np.zeros(n)
    for k in range(max(1, int(np.ceil(lo * L))), int(hi * L) + 1): x += rng.normal() * np.sin(2 * np.pi * k * t / L + rng.uniform(0, 6.283))
    return unit(x)


def wrap_add(buf, x, i):
    n = len(buf); i %= n; k = min(len(x), n - i); buf[i:i + k] += x[:k]
    if len(x) > k: buf[:len(x) - k] += x[k:]


def softclip(x, d): return np.tanh(x * d) / np.tanh(d)


# firing order effects and the pipe each engine speaks through: (Hz, decay s, level) of the exhaust's own resonances
KIT = {
    't': dict(rate=90.0, cyl=9, prop=40.0, res=((104, .0100, 1.0), (196, .0070, .95), (355, .0045, .75), (690, .0026, .50), (1350, .0014, .30), (2500, .0008, .16)),
              spread=.13, jitter=.018, hiss=(700, 5200), hiss_dec=.0030, hiss_lvl=.42, drive=1.7),
    'ct': dict(rate=100.0, cyl=8, prop=50.0, res=((118, .0070, .85), (238, .0055, 1.0), (470, .0036, .85), (930, .0021, .62), (1850, .0011, .40), (3300, .0006, .22)),
               spread=.09, jitter=.010, hiss=(1000, 6500), hiss_dec=.0022, hiss_lvl=.40, drive=2.1),
}


def firings(rng, side, n, rate=None, level=None):
    """the exhaust pulse train. rate(t) / level(t): arrays over the loop (Hz, 0..1); the pulse count is made whole (a multiple of the cylinders)"""
    K = KIT[side]
    r = np.full(n, K['rate']) if rate is None else rate
    ph = np.cumsum(r) / SR; want = max(1, round(ph[-1] / K['cyl'])) * K['cyl']; ph *= want / ph[-1]
    cyl = 1 + K['spread'] * rng.uniform(-1, 1, K['cyl'])
    if side == 'ct': cyl[::2] *= 1.16                      # the two banks blow on either side of the nose
    tone = 1 + .035 * rng.uniform(-1, 1, K['cyl'])
    m = int(.045 * SR); t = np.arange(m) / SR; rise = np.minimum(t / .0004, 1)
    x = np.zeros(n); h = np.zeros(n)
    hb = signal.butter(2, K['hiss'], 'bandpass', fs=SR, output='sos')
    for k in range(int(want)):
        c = k % K['cyl']; at = np.interp(k + K['jitter'] * rng.normal(), ph, np.arange(n)); i = int(at)
        lv = 1.0 if level is None else level[i % n]
        if lv < .02: continue
        a = cyl[c] * lv * (1 + .05 * rng.normal()); fr = at - i
        tt = np.maximum(t - fr / SR, 0)
        g = sum(l * np.exp(-tt / d) * np.sin(2 * np.pi * f * tone[c] * tt) for f, d, l in K['res'])
        wrap_add(x, g * rise * a, i)
        b = signal.sosfilt(hb, rng.normal(0, 1, m)) * np.exp(-t / K['hiss_dec']) * rise
        wrap_add(h, b * a, i)
    return unit(x), unit(h)


def engine(side, seed, far=False, L=4.0):
    rng = np.random.RandomState(seed); n = int(SR * L); t = np.arange(n) / SR; K = KIT[side]
    wander = 1 + .0045 * slow(rng, n, .25, 1.6)              # the revs hunt a little
    x, h = firings(rng, side, n, rate=K['rate'] * wander)
    breath = 1 + .06 * slow(rng, n, .5, 3.0)
    prop = (.60 + .40 * np.cos(2 * np.pi * K['prop'] * t)) * pnoise(rng, n, bp_g(110, 1000, 1))      # the blades chopping the air
    pt = sum(np.sin(2 * np.pi * K['prop'] * k * t + k) / k ** 1.3 for k in (1, 2, 3, 4))
    gears = pnoise(rng, n, bp_g(1500, 6000)) * (.75 + .25 * np.cos(2 * np.pi * K['rate'] / 2 * t))     # rockers and pushrods as a sheen, never as ticks
    y = x + h * K['hiss_lvl'] + unit(prop) * .30 + unit(pt) * .22 + unit(gears) * .035
    y = softclip(unit(y * breath) * .42, K['drive'])
    y = cfilt(y, hp_g(38, 2))
    if side == 't': y = cfilt(y, lambda f: bell(90, 2.0, -4.0)(f) * bell(420, .7, 5.5)(f) * bell(1300, .9, 3.0)(f))     # throat: less boom, more of the 200 to 1500 Hz buzz a small speaker still gives
    else: y = cfilt(y, lambda f: bell(100, 2.0, -3.0)(f) * bell(560, .8, 4.0)(f) * bell(1700, 1.0, 3.5)(f))
    if far:                                                  # over a kilometre of air: the top gone, the level breathing, a faint second path off the ground
        d = int(.011 * SR); y = y + .35 * np.roll(y, d)
        y = cfilt(y, lambda f: lp_g(900, 1)(f) * lp_g(2600, 2)(f)) * (1 + .16 * slow(rng, n, .5, 4.0))
    return y - y.mean()


def idle(side, seed, L=6.0):
    rng = np.random.RandomState(seed); n = int(SR * L); t = np.arange(n) / SR; K = KIT[side]
    rate = np.full(n, K['rate']); lev = np.ones(n)
    if side == 't':
        # blipped: cut for .35 to .6 s, the engine windmilling, then caught again; five uneven blips over the loop
        cuts = [(.55, .42), (1.62, .55), (2.95, .36), (3.92, .60), (5.18, .44)]
        k = np.zeros(n)
        for at, d in cuts: k = np.maximum(k, np.clip(np.minimum((t - at) / .035, (at + d - t) / .055), 0, 1))
        s = cfilt(k, lp_g(1.6, 1)); s = s / s.max()
        rate = K['rate'] * (1 - .13 * s); lev = 1 - .95 * k
        back = np.zeros(n)
        for at, d in cuts: back += np.exp(-np.maximum(t - at - d, 0) / .07) * (t > at + d)
        lev = lev * (1 + .35 * back)                        # it catches with a bark
    else:
        rate = K['rate'] * (1 + .02 * slow(rng, n, .5, 2.0))
    if side == 'ct':
        x, h = firings(rng, side, n, rate=rate, level=np.clip(.62 + .22 * slow(rng, n, 4.0, 22.0), .12, 1.2))
    else: x, h = firings(rng, side, n, rate=rate, level=lev)
    prop = (.55 + .45 * np.cos(2 * np.pi * K['prop'] * t)) * pnoise(rng, n, bp_g(90, 900, 1))
    y = unit(x + h * (K['hiss_lvl'] + .1)) * .9 + unit(prop) * .36
    y = cfilt(softclip(unit(y) * .26, K['drive']), hp_g(38, 2))
    y = cfilt(y, lambda f: bell(95, 2.0, -3.0)(f) * bell(450, .7, 5.0)(f) * bell(1400, .9, 2.0)(f))
    return y - y.mean()


def wind(seed, L=8.0):
    """mono: the slipstream past the pilot's head and the flying wires humming in it (narrow bands of noise, no pure tones)"""
    rng = np.random.RandomState(seed); n = int(SR * L)
    gust = 1 + .16 * slow(rng, n, .25, 1.5); buf = 1 + .12 * slow(rng, n, 2.0, 6.0)
    y = pnoise(rng, n, lambda f: bp_g(160, 1500, 1)(f)) * gust * buf + pnoise(rng, n, bp_g(1500, 7000)) * .30 * gust ** 2
    w = sum(a * pnoise(rng, n, bp_g(f * .985, f * 1.015, 3)) for f, a in ((232, 1.0), (348, .8), (522, .55), (790, .3)))
    y = unit(y) + unit(w) * .33 * np.maximum(.3, gust)
    return y - y.mean()


def dive(seed):
    rng = np.random.RandomState(seed); n = int(3.0 * SR); t = np.arange(n) / SR; u = t / t[-1]
    e = engine('t', seed + 1); r = 1.12 + .22 * u ** 1.3; pos = np.cumsum(r); e = np.interp(pos, np.arange(3 * len(e)), np.tile(e, 3))
    def sweepband(f0, f1, q):                                # a band of noise whose centre climbs: heterodyne a slow noise onto the swept carrier
        ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * u ** 1.2) / SR; bw = f0 / q
        lo = signal.butter(2, bw, fs=SR, output='sos')
        a, b = signal.sosfilt(lo, rng.normal(0, 1, n)), signal.sosfilt(lo, rng.normal(0, 1, n))
        return unit(a * np.cos(ph) - b * np.sin(ph))
    howl = sweepband(300, 440, 22) + .7 * sweepband(455, 660, 22) + .4 * sweepband(760, 1120, 18)
    rush = unit(signal.sosfilt(signal.butter(1, [250, 3200], 'bandpass', fs=SR, output='sos'), rng.normal(0, 1, n)))
    y = unit(e) * .9 + unit(howl) * (.12 + .45 * u) + rush * (.15 + .65 * u ** 1.4)
    y *= .16 + .84 * u ** 1.7
    y *= np.minimum(1, t / .25) * np.clip((t[-1] - t) / .45, 0, 1) ** .8      # it pulls out: the rush lets go rather than being cut
    return y - y.mean()


def _tear(rng, n, lo, hi, depth):
    """the ragged edge on tearing air: a random gain that jumps about lo to hi times a second"""
    g = signal.sosfilt(signal.butter(2, [lo, hi], 'bandpass', fs=SR, output='sos'), rng.normal(0, 1, n)); return np.clip(1 + depth * unit(g), .08, 3)


def shell_in(seed, v):
    """a 15 cm or 6-inch howitzer shell falling near: speed and miss distance give the rise (1/distance) and how far off the top end is still eaten"""
    rng = np.random.RandomState(seed); L = SHELL_LEAD + TAILROOM; n = int(L * SR); t = np.arange(n) / SR
    V, r0 = ((290., 26.), (310., 34.), (265., 22.), (300., 44.))[v % 4]
    r = np.maximum(SHELL_LEAD - t, 0) * V + r0
    amp = (r0 / r) ** .72                                    # a little less than the true 1/distance: the ear (and a game mix) needs the first second
    out = np.zeros(n); blk, hop = 2048, 512; w = np.hanning(blk); nz = rng.normal(0, 1, n + blk); ff = np.fft.rfftfreq(blk, 1 / SR)
    fc0 = (330, 285, 380, 310)[v % 4]
    for i in range(0, n - blk // 2, hop):
        rr = r[min(i + blk // 2, n - 1)]; q = np.log2(rr / r0)
        top = 6500 / (1 + (rr / 110.) ** 1.1)                # the air takes the top end
        fc = fc0 * (1.10 - .16 * min(1, i / n))              # a very slight sink, no glide
        g = (hp_g(110, 1)(ff) * lp_g(top, 1)(ff)) * (1 + 1.5 * np.exp(-(np.log2(np.maximum(ff, 1) / fc) / .55) ** 2)) / (1 + (ff / 1100.) ** .6)
        s = np.fft.irfft(np.fft.rfft(nz[i:i + blk] * w) * g, blk) * w; m = min(blk, n - i); out[i:i + m] += s[:m]
    q = signal.sosfiltfilt(signal.butter(1, 6, fs=SR, output='sos'), out ** 2)
    out = out / np.sqrt(np.maximum(q, 1e-12))                # level the band changes out, then the 1/distance rise alone sets the loudness
    near = np.clip(1 - np.log2(r / r0) / 4.2, 0, 1)
    out *= 1 + (_tear(rng, n, 16, 70, .42) - 1) * (.35 + .65 * near)      # tearing linen, plainer as it nears
    out *= 1 + (_tear(rng, n, 3, 9, .20) - 1)
    y = out * amp
    y[int(SHELL_LEAD * SR):] *= np.linspace(1, 0, n - int(SHELL_LEAD * SR)) ** 1.5
    return softclip(y / np.max(np.abs(y)), 1.6) * np.minimum(1, t / .30)


def bomb_in(seed, v):
    """a 3-inch or light minenwerfer bomb: slow (about 90 m/s), it wobbles on its fins: soft puffs of low noise getting quicker and nearer"""
    rng = np.random.RandomState(seed); L = BOMB_LEAD + TAILROOM; n = int(L * SR); t = np.arange(n) / SR; u = np.minimum(t / BOMB_LEAD, 1)
    f0, f1 = ((8.5, 12.5), (6.0, 9.0), (10.5, 14.0), (7.2, 11.0))[v % 4]
    ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * u ** 1.5) / SR + v
    puff = (.5 + .5 * np.sin(ph + .5 * np.sin(ph))) ** 1.4
    lo = unit(signal.sosfilt(signal.butter(2, [120 + 20 * v, 620], 'bandpass', fs=SR, output='sos'), rng.normal(0, 1, n)))
    hi = unit(signal.sosfilt(signal.butter(1, [600, 2600], 'bandpass', fs=SR, output='sos'), rng.normal(0, 1, n)))
    y = lo * (.42 + .58 * puff) + hi * (.10 + .20 * u) * (.35 + .65 * puff)
    r = np.maximum(BOMB_LEAD - t, 0) * 90. + 16.
    y *= (16. / r) ** .8
    y[int(BOMB_LEAD * SR):] *= np.linspace(1, 0, n - int(BOMB_LEAD * SR)) ** 1.5
    return y * np.minimum(1, t / .22)
