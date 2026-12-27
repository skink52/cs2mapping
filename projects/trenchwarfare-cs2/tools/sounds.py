"""mg_trenchwarfare sounds: everything synthesised (numpy / scipy, 44.1 kHz, no samples) + the tw.* sound events, merged into
the addon's soundevents_addon.vsndevts (block "mg_trenchwarfare", re-runnable; nothing else in the file is touched).
Method from projects/monsoon-cs2/tools/sounds.py (loops from noise that is periodic over the file, whole cycles, smpl + cue
markers, no crossfade; a numeric listen-check that reads every wav back from disk).

usage: sounds.py <addon content out> <template soundevents_addon.vsndevts> [--no-check] [--pending DIR]
       sounds.py --template-wavs <addon content out>    only the synthesised stand-ins for the addon template's sounds/bird_01-06,
                                                        interior_01, vent_01 (same names; step 12), checked; events untouched
  writes  <addon>/sounds/tw/*.wav                        16-bit PCM 44.1 kHz; loops carry smpl + cue markers
          <addon>/soundevents/soundevents_addon.vsndevts  the template (the live addon file, read only) with our block replaced
          ../out/sounds_report.json                       the listen-check (peak, RMS, DC, loop seam, spectrum, length)
          --pending DIR (default ../out/step8/pending_sounds): sounds made and checked but NOT shipped, because nothing plays
                         them yet (they need a script or map hook first; none since 12 Nov 2026: the last three were wired by
                         tools/patch_sounds.py and the script, docs/SOUNDS.md)
  exits 1 if a check fails (clipping, DC offset, a loop seam that would click, a spectrum that is not what the sound should be,
  an event naming a missing file, a shipped file no event uses, a contract event missing).

Events (docs/CONTRACT.md "Sound events"; docs/SOUNDS.md for the design):
  tw.mortar_launch   3D 4500    Stokes / Minenwerfer: cartridge cough, tube ring, the bomb leaving (2 variants)
  tw.mortar_whistle  3D 3500    2.0 s falling whistle, loudest at the end (the script starts it 2.0 s before the impact)
  tw.mortar_impact   3D 9000    HE burst: crack, boom, clods coming down, rolling tail (3 variants)
  tw.plane_engine    3D 7000    loop: 9-cylinder rotary at 1200 rpm (90 Hz firing, 40 Hz two-blade prop)
  tw.plane_gun       3D 7000    twin synchronised MGs, two rounds per event (the script plays one every 2nd round, 3 variants)
  tw.ambient_blast   3D 9000    = the impact files (kept for older map wiring)
  tw.whistle_attack  flat       the company officer's whistle, over the top: tw_whistle_attack (script, LOBBY_RESPAWN after round start)
  tw.flare_pop       3D 3500    a Very pistol fired from the trench, the star tearing away upward: tw_flare_pop_1..4 (script, 77_flares)
  tw.flare_burn      3D 2000    the magnesium star burning overhead, guttering out: tw_flare_burn_1..4 (follow tw_flare_N)
  tw.gas_alarm       3D 2500    a hand rattle and a struck shell case: tw_gas_snd_1..4 at a gas cloud (script, 79_gas)
  tw.mine_fuse       3D 900     the fuse of the small charge, exactly CONFIG.MINE.CHARGE.FUSE s: a hiss that gets faster and higher: tw_mine_fuse_<tg> (81_mine)
  tw.mine_blast      3D 3200    the charge in its room: crack, pressure, a roll down the drives, earth and timber coming down: tw_mine_snd_<tg>
  tw.mine_ring       flat 500   the ears after it, for whoever stood near (its emitter stands under the room, so the ground above hears none): tw_mine_ring_<tg>
  tw.mine_out_ct/_t  3D 1400    "get out" in CS2's own voices (SAS, GSG 9), by reference: tw_mine_shout_<tg>_ct / _t
  tw.plane_dive      3D 5000    a biplane diving: engine winding up, rigging howling: tw_plane_dive_1..4 (script pool, 60_air)
  tw.amb.rain_tin    3D 600     loop: rain on the shelters' elephant iron: tw_rain_tin_<tg>_1..3 (map: relay tw_rain OnUser1 / OnUser2)
  tw.amb.front       soundscape parent (env_soundscape in the map) -> tw.amb.wind (stereo loop), tw.amb.barrage (stereo loop:
                     drumfire beyond the horizon), tw.amb.guns, tw.amb.shells, tw.amb.mg, tw.amb.whistles, tw.amb.planes (ours,
                     random around the player) + tw.amb.crows, tw.amb.rifles, tw.amb.whiz (stock files)
"""
import os, sys, json, struct, re
import numpy as np
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sndevents as E
import snd_air as AIR

SR = 44100
TAG = 'mg_trenchwarfare'
SUB = 'sounds/tw'


# ---------------------------------------------------------------- dsp helpers (monsoon's, generic)
def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), x)


def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'lowpass', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'highpass', fs=SR, output='sos'), x)


def _unit(x):
    return x / (np.std(x) + 1e-12)


def bn(rng, n, lo, hi, order=2):
    return _unit(bp(rng.normal(0, 1, n), lo, hi, order))


def hn(rng, n, f, order=2):
    return _unit(hp(rng.normal(0, 1, n), f, order))


def ln(rng, n, f, order=2):
    return _unit(lp(rng.normal(0, 1, n), f, order))


def env(n, att, dec, hold=0.0):
    """attack (linear, s) then exponential decay (time constant s) after an optional hold"""
    t = np.arange(n) / SR
    return np.minimum(t / max(att, 1e-6), 1.0) * np.exp(-np.maximum(t - att - hold, 0) / dec)


def sweep(n, f0, f1, tau):
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / tau)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def shaped_noise(n, rng, shape):
    """noise exactly periodic over n samples with magnitude spectrum shape(f): the building block of every seamless loop"""
    spec = np.fft.rfft(rng.normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    x = np.fft.irfft(spec * shape(f), n)
    return x / (np.std(x) + 1e-12)


def band(lo, hi, soft=0.25):
    def s(f):
        f = np.maximum(f, 1e-3)
        a = 1.0 / (1.0 + (lo / f) ** (2 / soft * 0.5 + 2)); b = 1.0 / (1.0 + (f / hi) ** (2 / soft * 0.5 + 2))
        return a * b
    return s


def reverb(x, sec, rng, tau, wet, lo=60.0, hi=1800.0, pre=0.03, echoes=()):
    """x + wet * (x convolved with a decaying band-limited noise tail) + discrete echoes [(delay s, gain, lowpass Hz)]"""
    n = int(SR * sec); t = np.arange(n) / SR
    ir = bn(rng, n, lo, hi) * np.exp(-t / tau) * (t >= pre)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
    out = np.concatenate([x, np.zeros(n)])
    w = signal.fftconvolve(x, ir)
    w = np.concatenate([w, np.zeros(len(out) - len(w))])[:len(out)]
    out = out + wet * w * (np.max(np.abs(x)) / (np.max(np.abs(w)) + 1e-12))
    for delay, gain, f in echoes:
        d = int(delay * SR); e = lp(x, f) * gain; m = min(len(e), len(out) - d)
        if m > 0: out[d:d + m] += e[:m]
    return out


def circ_reverb(x, rng, tau, wet, lo=40.0, hi=600.0, sec=3.0):
    """reverb for a LOOP: circular convolution, so the tail of the end runs into the start and the file stays periodic"""
    n = len(x); m = min(int(SR * sec), n)
    t = np.arange(m) / SR
    ir = np.zeros(n); ir[:m] = bn(rng, m, lo, hi) * np.exp(-t / tau)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-12
    w = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(ir), n)
    return x + wet * w * (np.std(x) / (np.std(w) + 1e-12))


def circ_lp(x, f):
    """zero-phase low-pass in the frequency domain (periodic: keeps a loop seamless)"""
    n = len(x); F = np.fft.rfftfreq(n, 1.0 / SR)
    return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (F / f) ** 4), n)


def place_wrap(buf, x, at):
    """add x into buf at sample `at`, wrapping round the end (loops)"""
    n = len(buf); i = int(at) % n
    k = min(len(x), n - i); buf[i:i + k] += x[:k]
    if len(x) > k: place_wrap(buf, x[k:], 0)


def clip(x, drive=1.0):
    return np.tanh(x * drive) / np.tanh(drive)


def fade_out(x, sec):
    n = min(len(x), int(SR * sec)); x = x.copy(); x[-n:] *= np.linspace(1, 0, n) ** 2
    return x


def fade_in(x, sec):
    n = min(len(x), int(SR * sec)); x = x.copy(); x[:n] *= np.linspace(0, 1, n)
    return x


def norm(x, peak=0.92):
    return x / (np.max(np.abs(x)) + 1e-12) * peak


def place(buf, x, at):
    i = int(at * SR); m = min(len(x), len(buf) - i)
    if m > 0: buf[i:i + m] += x[:m]


def distant(x, rng, sec=1.6, tau=0.6, wet=0.7, lo=40, hi=1500, cut=None, echoes=()):
    """the far side of the line: high end gone, a long outdoor tail"""
    if cut: x = lp(x, cut, 3)
    return fade_out(reverb(x, sec, rng, tau, wet, lo, hi, pre=0.06, echoes=echoes), min(1.0, sec * 0.6))


# ---------------------------------------------------------------- recordings (17 Nov 2026)
# The user: "the plane sounds are very cartoony, and the mortar sound doesn't carry much weight". The aircraft and the mortars now
# layer real recordings from the stock game's own files (CS:GO's csgo/pak01 VPK on this PC: prop-plane passes, HE grenade and C4
# detonations, close thunder, debris) under the synthesised parts. Valve content inside a Valve-game addon; nothing is committed to
# git (read from the install at build time). Without the VPK (another PC) every recipe falls back to its synthesised version.
STOCK_VPK = 'C:/source1/links/csgo/pak01'
_VPK = {}


def stock(path, start=0.0, dur=None):
    """a stock recording (path under sound/) as mono float at SR, cut to [start, start + dur] s; None when the VPK is missing"""
    if 'dir' not in _VPK:
        try:
            import vpkdir
            _VPK['dir'] = vpkdir.read_dir(STOCK_VPK + '_dir.vpk')
        except Exception as e:
            print('sounds: stock VPK not readable (%s): synthesised fallbacks' % e); _VPK['dir'] = None
    d = _VPK['dir']
    if not d or 'sound/' + path not in d: return None
    ai, off, ln, pre = d['sound/' + path][:4]
    data = pre
    if ln:
        with open(STOCK_VPK + '_%03d.vpk' % ai, 'rb') as f: f.seek(off); data = pre + f.read(ln)
    import io
    from scipy.io import wavfile
    sr, x = wavfile.read(io.BytesIO(data))
    x = x.astype(float) / (32768.0 if x.dtype.kind == 'i' else 1.0)
    if x.ndim > 1: x = x.mean(axis=1)
    if sr != SR:
        from math import gcd
        g = gcd(SR, sr); x = signal.resample_poly(x, SR // g, sr // g)
    i0 = int(start * SR); x = x[i0:] if dur is None else x[i0:i0 + int(dur * SR)]
    return x - np.mean(x)


def onset(x, thr=0.25):
    """index of the first sample above thr x the peak (the transient)"""
    a = np.abs(x); return int(np.argmax(a > thr * a.max()))


def pitch(x, ratio):
    """resample by ratio (> 1 higher and shorter), a plain varispeed"""
    pos = np.arange(0, len(x) - 1, ratio); return np.interp(pos, np.arange(len(x)), x)


def fit(x, n):
    y = np.zeros(n); m = min(n, len(x)); y[:m] = x[:m]; return y


# ---------------------------------------------------------------- wav output
def wav_bytes(x, loop=False):
    """x: (n,) mono or (n, 2) stereo float -1..1. loop=True adds cue + smpl markers over the whole file."""
    x = np.asarray(x, float)
    ch = 1 if x.ndim == 1 else x.shape[1]
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype('<i2').tobytes(); n = len(x)
    fmt = struct.pack('<HHIIHH', 1, ch, SR, SR * 2 * ch, 2 * ch, 16)
    chunks = b'fmt ' + struct.pack('<I', len(fmt)) + fmt
    if loop:
        cue = struct.pack('<I', 1) + struct.pack('<II4sIII', 1, 0, b'data', 0, 0, 0)
        smpl = struct.pack('<9I', 0, 0, int(1e9 / SR), 60, 0, 0, 0, 1, 0) + struct.pack('<6I', 1, 0, 0, n - 1, 0, 0)
        chunks += b'cue ' + struct.pack('<I', len(cue)) + cue + b'smpl' + struct.pack('<I', len(smpl)) + smpl
    chunks += b'data' + struct.pack('<I', len(pcm)) + pcm
    return b'RIFF' + struct.pack('<I', 4 + len(chunks)) + b'WAVE' + chunks


SOUNDS = {}      # name -> (array, loop, expectations, shipped)


def add(name, x, loop=False, ship=True, **expect):
    x = np.asarray(x, float)
    if not loop:                                  # one-shots: 3 ms in, 12 ms out, so a retrigger never clicks
        x = x.copy(); a = int(SR * 0.003); b = int(SR * 0.012)
        ra = np.linspace(0, 1, a); rb = np.linspace(1, 0, b)
        if x.ndim == 1: x[:a] *= ra; x[-b:] *= rb
        else: x[:a] *= ra[:, None]; x[-b:] *= rb[:, None]
    x = x - np.mean(x, axis=0)
    SOUNDS[name] = (norm(x), loop, expect, ship)


# ================================================================ mortars
def make_launch(rng, v):
    """Stokes 3-inch / Minenwerfer: the bomb slides down the tube, the cartridge fires: a hollow cough, the tube ringing,
    the bomb tearing away overhead, a short field tail (about 2.2 s)"""
    n = int(SR * 1.0); t = np.arange(n) / SR
    crack = hn(rng, n, 1200) * env(n, 0.0004, 0.006)
    cough = bn(rng, n, 160, 1400) * env(n, 0.001, 0.045 + 0.01 * v)
    boom = sweep(n, 140 - 15 * v, 46, 0.035) * env(n, 0.002, 0.16)
    ring = sum(a * np.sin(2 * np.pi * f * t + i) * env(n, 0.002, d) for i, (f, a, d) in
               enumerate(((236 + 18 * v, 0.6, 0.22), (566, 0.35, 0.15), (1012 - 40 * v, 0.2, 0.09), (1731, 0.08, 0.05))))
    leave = np.zeros(int(SR * 0.9))
    nl = len(leave); tl = np.arange(nl) / SR                          # the bomb leaving: a rising, fading rip of air
    fc = 500 + 1600 * (1 - np.exp(-tl / 0.18))
    nz = rng.normal(0, 1, nl); out_ = np.zeros(nl); blk = 1024; hop = 256; w = np.hanning(blk)
    for i in range(0, nl - blk, hop):
        seg = np.fft.rfft(nz[i:i + blk] * w); ff = np.fft.rfftfreq(blk, 1.0 / SR)
        out_[i:i + blk] += np.fft.irfft(seg * band(fc[i] * 0.6, fc[i] * 1.8)(ff), blk) * w
    leave = _unit(out_) * env(nl, 0.02, 0.22)
    x = clip(crack * 0.8 + cough * 1.4 + boom * 1.2 + ring * 0.55, 1.8)
    place(x, leave * 0.32, 0.02)
    return fade_out(reverb(x, 1.3, rng, 0.36, 0.38, 70, 2000, pre=0.03, echoes=((0.29 + 0.03 * v, 0.14, 700),)), 0.5)


def make_impact(rng, v):
    """HE burst in wet ground: crack, boom, the ground thump, clods and mud coming down, rolling tail (about 4.4 s)"""
    n = int(SR * 1.9); t = np.arange(n) / SR
    crack = rng.normal(0, 1, n) * env(n, 0.0003, 0.010 + 0.002 * v)
    blast = bn(rng, n, 80, 1500) * env(n, 0.001, 0.13)
    boom = sweep(n, 110 - 8 * v, 34, 0.06) * env(n, 0.002, 0.34 + 0.04 * v)
    sub = np.sin(2 * np.pi * (41 - 2 * v) * t) * env(n, 0.005, 0.42)
    deb = np.zeros(n)
    for _ in range(90 + 20 * v):
        at = 0.18 + rng.gamma(2.2, 0.26)
        if at > 1.75: continue
        m = int(SR * rng.uniform(0.012, 0.05))
        clod = bp(rng.normal(0, 1, m + 64), rng.uniform(180, 700), rng.uniform(1200, 4200))[:m] * env(m, 0.0006, m / SR / 4)
        place(deb, clod * rng.uniform(0.2, 1.0) * np.exp(-at / 0.7), at)
    splat = hn(rng, n, 1500) * env(n, 0.25, 0.42) * 0.35               # mud and water coming down
    punch = bn(rng, n, 300, 3200) * env(n, 0.0006, 0.09)
    x = clip(crack * 1.3 + punch * 1.6 + blast * 1.9 + boom * 0.85 + sub * 0.4 + deb * 0.9 + splat * 0.30, 2.4)
    x = reverb(x, 2.6, rng, 0.75, 0.50, 50, 1900, pre=0.05, echoes=((0.37 + 0.06 * v, 0.20, 450), (0.9, 0.12, 280), (1.5, 0.07, 190)))
    return fade_out(x, 1.0)


# ================================================================ ambience
def make_wind(rng):
    """16 s stereo loop: wind across open, wrecked ground: a broad bed, slow gusts, the barbed wire singing faintly.
    Every gust and every swell is a whole number of cycles over the loop."""
    L = 16.0; n = int(SR * L); t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for c in range(2):
        bed = shaped_noise(n, rng, band(70, 900))
        hiss = shaped_noise(n, rng, band(900, 5000))
        g = 0.62 + 0.20 * np.sin(2 * np.pi * (2 + c) / L * t + rng.uniform(0, 6)) + 0.12 * np.sin(2 * np.pi * (5 - c) / L * t + rng.uniform(0, 6)) \
            + 0.06 * np.sin(2 * np.pi * 11 / L * t + rng.uniform(0, 6))
        wire = sum(shaped_noise(n, rng, band(f * 0.985, f * 1.015, soft=0.05)) * a for f, a in ((612 + 40 * c, 1.0), (933, 0.6), (1404, 0.35)))
        wire *= np.clip(g - 0.7, 0, 1) * 4                               # the wire only sings in the gusts
        out[:, c] = bed * g * 0.55 + hiss * g ** 2 * 0.16 + wire * 0.05
    return out


def make_barrage(rng):
    """20 s stereo loop: drumfire beyond the horizon: a continuous low rumble, many dull thuds rolling into each other,
    the odd heavier one, all low-passed by distance. Thuds wrap round the loop end; the tail is a circular reverb."""
    L = 20.0; n = int(SR * L); t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for c in range(2):
        thuds = np.zeros(n)
        k = 0
        at = rng.uniform(0, 0.3)
        while at < L:
            m = int(SR * 0.9); th = sweep(m, 64 + rng.uniform(-8, 10), 30, 0.07) * env(m, 0.012, 0.24) + \
                ln(rng, m, 220) * env(m, 0.010, 0.12) * 0.5
            g = rng.uniform(0.25, 0.8) * (1.6 if rng.rand() < 0.08 else 1.0)
            place_wrap(thuds, th * g, at * SR)
            at += rng.exponential(0.32); k += 1
        thuds = circ_lp(thuds, 260)
        rumble = shaped_noise(n, rng, band(22, 140)) * (0.8 + 0.2 * np.sin(2 * np.pi * (3 + c) / L * t + c))
        x = thuds * 1.0 + rumble * 0.35
        out[:, c] = circ_reverb(x, rng, 1.1, 0.8, 25, 300)
    return out


def make_far_guns(rng, v):
    """heavy guns a few kilometres back: 1-4 dull reports with long echoes along the valley (about 4 s)"""
    x = np.zeros(int(SR * 3.4))
    shots = [1, 2, 3, 4][v % 4]
    at = 0.1
    for k in range(shots):
        m = int(SR * 0.9)
        th = sweep(m, 74, 32, 0.07) * env(m, 0.010, 0.26) + ln(rng, m, 300) * env(m, 0.012, 0.16) * 0.55
        place(x, th * rng.uniform(0.7, 1.0), at)
        at += rng.uniform(0.35, 0.9)
    return fade_out(reverb(lp(x, 520), 2.4, rng, 0.85, 0.75, 30, 450, pre=0.08, echoes=((0.7, 0.3, 260), (1.5, 0.18, 180))), 1.2)


def make_far_shell(rng, v):
    """a shell bursting a few hundred metres down the line: a crump, dirt, a long tail; variant 2 is heard coming in"""
    x = make_impact(rng, v % 3)
    x = lp(x, 900 + 300 * v, 3)
    if v == 2:
        w = AIR.shell_in(int(rng.randint(1 << 30)), 1)[int(SR * 0.6):]
        w = lp(w, 1500) * 0.30
        x = np.concatenate([w, x])
    return fade_out(reverb(x, 1.8, rng, 0.7, 0.55, 40, 900, pre=0.06), 1.0)


def make_mg_far(rng, v):
    """a Maxim / Vickers a few hundred metres off: bursts at 8 rounds a second, each round a dull knock, distance
    taking the crack away (2.5-4 s)"""
    plan = [[(0.05, 18)], [(0.05, 7), (1.25, 9)], [(0.05, 4), (0.75, 5), (1.6, 12)]][v]
    L = max(a + k / 8.0 for a, k in plan) + 0.4
    x = np.zeros(int(SR * L))
    rate = 8.0 + 0.6 * v
    for at, k in plan:
        for i in range(k):
            m = int(SR * 0.12)
            sh = bn(rng, m, 300, 2200) * env(m, 0.0006, 0.012) * 0.9 + sweep(m, 160, 70, 0.015) * env(m, 0.001, 0.03)
            place(x, sh * rng.uniform(0.75, 1.0), at + i / rate + rng.uniform(-0.004, 0.004))
    return distant(x, rng, sec=1.4, tau=0.45, wet=0.65, lo=60, hi=1800, cut=1700, echoes=((0.42, 0.18, 900),))


def whistle_blast(rng, dur, f0=3050.0, pea=27.0, shape='long'):
    """an officer's pea whistle (Acme Thunderer): a bright carrier warbled by the pea"""
    n = int(SR * dur); t = np.arange(n) / SR
    fm = 1 + 0.035 * np.sin(2 * np.pi * pea * t) + 0.006 * np.sin(2 * np.pi * 5.2 * t)
    ph = 2 * np.pi * np.cumsum(f0 * fm) / SR
    am = 0.72 + 0.28 * np.sin(2 * np.pi * pea * t + 0.6)
    a = np.minimum(t / 0.03, 1.0) * np.minimum((dur - t) / 0.06, 1.0).clip(0)
    if shape == 'rise': a *= 0.6 + 0.4 * np.minimum(t / (dur * 0.4), 1)
    breath = bn(rng, n, 2500, 7000) * 0.10
    return (np.sin(ph) + 0.18 * np.sin(2 * ph) + breath) * am * a


def make_whistles(rng, v):
    """whistles blowing somewhere along the line (another company going over): one long blast, three short ones, or two
    whistles answering each other further away (about 3 s)"""
    x = np.zeros(int(SR * 3.0))
    if v == 0:
        place(x, whistle_blast(rng, 1.3, 3020, 27, 'rise'), 0.1)
    elif v == 1:
        for k in range(3): place(x, whistle_blast(rng, 0.26, 3110, 31), 0.1 + k * 0.42)
    else:
        place(x, whistle_blast(rng, 0.9, 2950, 25), 0.1)
        place(x, whistle_blast(rng, 1.0, 3240, 29) * 0.5, 0.75)
    x = hp(x, 600)
    return distant(x, rng, sec=1.6, tau=0.55, wet=0.75, lo=500, hi=4500, cut=5200, echoes=((0.55, 0.22, 2500),))


# ================================================================ recorded layers (17 Nov 2026; see stock() above)
def rec_launch(rng, v, synth):
    """mortar launch with weight: a heavy recorded thump (thumper_dust) and a pitched-down HE transient for the tube's boom,
    under the synthesised cough / ring / bomb leaving"""
    th = stock('ambient/machines/thumper_dust.wav'); he = stock('weapons/hegrenade/hegrenade_detonate_0%d.wav' % (2 + v))
    if th is None or he is None: return synth
    n = len(synth)
    th = th[onset(th):]; th = fade_out(lp(fit(th, int(1.4 * SR)), 900), 0.6)
    he = he[onset(he):]; boom = fade_out(lp(fit(pitch(he, 0.55), int(1.2 * SR)), 260, 3), 0.7)    # an octave down: the tube's boom
    sub = np.sin(2 * np.pi * (38 + 3 * v) * np.arange(int(0.5 * SR)) / SR) * env(int(0.5 * SR), 0.004, 0.16)
    x = synth * 0.9 + fit(th, n) * 0.5 * _pk(th) + fit(boom, n) * 0.6 * _pk(boom) + fit(sub, n) * 0.35
    return clip(x / np.max(np.abs(x)), 1.25)


def _pk(x): return 1.0 / (np.max(np.abs(x)) + 1e-9)


def rec_impact(rng, v, synth):
    """mortar impact with weight: a recorded HE detonation for the burst, close thunder (low-passed) for the ground-shaking
    body and the long roll, recorded debris coming down, a pressure thump, then the synthesised crack / clods / mud on top"""
    he = stock('weapons/hegrenade/hegrenade_detonate_0%d.wav' % (1 + v))
    c4 = stock('weapons/c4/c4_explode1.wav')
    th = stock('ambient/weather/thunderstorm/thunder_%d.wav' % (2 + v % 2) if v < 2 else 'ambient/ambience/rainscapes/thunder_close03.wav')
    deb = stock('weapons/debris%d.wav' % (1 + v % 2))
    if he is None or th is None: return synth
    n = len(synth)
    he = he[onset(he):]; he = fit(he, n) * _pk(he)
    body = np.zeros(n)
    if c4 is not None:
        c4 = c4[onset(c4):]; body = lp(fit(c4, n), 1400, 2) * _pk(c4)               # the big one's chest punch
    th = th[max(0, onset(th, 0.5) - int(0.05 * SR)):]                              # thunder from just before its main crack
    roll = lp(fit(th, n), 180, 3) * _pk(th) * np.minimum(1, np.arange(n) / (0.04 * SR))
    roll = fade_out(roll, 1.4)
    d = np.zeros(n)
    if deb is not None: place(d, deb * _pk(deb) * 0.6, 0.30 + 0.05 * v); place(d, pitch(deb, 0.8) * _pk(deb) * 0.4, 0.55 + 0.07 * v)
    t = np.arange(int(0.6 * SR)) / SR
    thump = fit(np.sin(2 * np.pi * (36 - 2 * v) * t) * np.exp(-t / 0.18), n)
    crack = hp(he, 450, 2) * 1.2                                        # the burst's own crack brought forward: it carries
    x = he * 0.85 + crack + body * 0.45 + roll * 0.6 + d * 0.8 + thump * 0.45 + synth * 0.75
    return fade_out(clip(x / np.max(np.abs(x)), 1.35), 0.8)


def rec_arty(rng, v):
    """round 2 (18 Nov 2026): far artillery from recordings, a battery firing and its shells landing a few km off: a distant HE
    detonation or close thunder, low-passed and given an outdoor tail (about 6 s); synthesised fallback without the VPK"""
    src = stock(('weapons/hegrenade/explode3_distant.wav', 'weapons/hegrenade/explode4_distant.wav', 'ambient/weather/thunder_distant_03.wav',
                 'weapons/hegrenade/explode5_distant.wav')[v])
    if src is None: return make_far_guns(rng, v)
    s = src[onset(src):] * _pk(src)
    s = fit(lp(s, 700 - 80 * v, 2), int(6.0 * SR))
    if v % 2:                                                          # a second, nearer report a moment later
        place(s, lp(src[onset(src):] * _pk(src), 900, 2)[:int(3 * SR)] * 0.55, 0.9 + 0.3 * v)
    return fade_out(distant(s, rng, sec=2.2, tau=0.8, wet=0.55, lo=30, hi=900), 1.6)


def make_gallery(rng):
    """round 2: 12 s loop under the ground: the barrage felt through the earth (very low), water dripping, the timber sets creaking
    under the weight; whole cycles and wrap-around placement, so it loops without a crossfade (monsoon's method)"""
    L = 12.0; n = int(SR * L); t = np.arange(n) / SR
    rumble = circ_lp(shaped_noise(n, rng, band(18, 140)), 120) * (0.7 + 0.3 * np.cos(2 * np.pi * t / L * 3 + 0.7))
    x = rumble / (np.max(np.abs(rumble)) + 1e-9) * 0.55
    for _ in range(26):                                                # drips: a falling plink with a short cave ring
        m = int(SR * 0.35); tt = np.arange(m) / SR; f0 = rng.uniform(1300, 2600)
        d = np.sin(2 * np.pi * (f0 * tt + 900 * tt ** 2)) * np.exp(-tt / 0.03)
        d = d + 0.35 * np.sin(2 * np.pi * f0 * 1.5 * tt) * np.exp(-tt / 0.12)
        place_wrap(x, d * rng.uniform(0.08, 0.22), int(rng.uniform(0, n)))
    for _ in range(5):                                                 # timber creaks: a slow, rough, falling groan
        m = int(SR * rng.uniform(0.5, 1.1)); tt = np.arange(m) / SR
        f = rng.uniform(140, 260) * (1 - 0.25 * tt / tt[-1])
        g = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.6 * np.sign(np.sin(2 * np.pi * rng.uniform(18, 32) * tt)))
        g = bp(g, 120, 1400) * env(m, 0.08, m / SR / 3)
        place_wrap(x, g * rng.uniform(0.12, 0.25), int(rng.uniform(0, n)))
    x = x - np.mean(x)
    x = clip(x / np.max(np.abs(x)), 1.1)
    return np.stack([x, np.roll(x, int(0.045 * SR))], 1)             # a little width (a periodic shift keeps the loop seamless)


def make_rain_tin(rng):
    """12 s stereo loop: rain on corrugated iron (the shelters' elephant iron): many small pings, a ringing sheet, a bed of
    rain; drops placed with wrap-around"""
    L = 12.0; n = int(SR * L)
    out = np.zeros((n, 2))
    for c in range(2):
        drops = np.zeros(n)
        for _ in range(int(L * 160)):
            m = int(SR * 0.03); f = rng.uniform(2200, 6500)
            tt = np.arange(m) / SR
            d = np.sin(2 * np.pi * f * tt) * np.exp(-tt / rng.uniform(0.003, 0.012)) + bn(rng, m, 1500, 8000) * np.exp(-tt / 0.002) * 0.6
            place_wrap(drops, d * rng.uniform(0.1, 1.0) ** 2, rng.uniform(0, n))
        sheet = circ_reverb(drops, rng, 0.25, 0.6, 300, 3000, sec=1.0)
        bed = shaped_noise(n, rng, band(1200, 9000))
        out[:, c] = sheet * 0.8 + bed * 0.25
    return out


def make_whistle_attack(rng):
    """1.8 s: the company officer's whistle close by: over the top (a round-start stinger)"""
    x = np.zeros(int(SR * 1.8))
    place(x, whistle_blast(rng, 0.16, 3080, 30), 0.02)
    place(x, whistle_blast(rng, 1.25, 3060, 28, 'rise'), 0.3)
    return fade_out(reverb(hp(x, 500), 0.8, rng, 0.25, 0.25, 800, 6000), 0.3)


# ================================================================ star shells (10 Dec 2026: tools/patch_flares.py emitters, 77_flares)
def make_flare_pop(rng):
    """3.4 s (2.2 s and its field tail): a Very pistol fired from the trench: a dull cartridge thump, a short crack, then the star tearing away upward (a fizzing
    whoosh that loses its top end as it climbs) and a light field tail"""
    L = 2.2; n = int(SR * L); t = np.arange(n) / SR
    x = np.zeros(n)
    m = int(SR * 0.25); tt = np.arange(m) / SR
    thump = np.sin(2 * np.pi * 110 * tt * (1 - 0.25 * tt / 0.25)) * np.exp(-tt / 0.045)
    crack = bn(rng, m, 400, 3500) * np.exp(-tt / 0.012)
    place(x, thump * 0.9 + crack * 0.7, 0.005)
    # the climb: 1.4 s of fizz, bright at first, darker and quieter as it goes up (two bands, the high one fading faster)
    k = int(SR * 1.7); tk = np.arange(k) / SR
    hi = bn(rng, k, 2500, 9000) * np.exp(-tk / 0.35)
    md = bn(rng, k, 700, 2500) * np.exp(-tk / 0.7)
    flut = 1 + 0.35 * ln(rng, k, 18)
    whoosh = (hi * 0.8 + md * 0.6) * flut * np.minimum(1, tk / 0.03)
    place(x, whoosh * 0.55, 0.02)
    return fade_out(reverb(x, 1.2, rng, 0.3, 0.25, 200, 6000), 0.25)


def make_flare_burn(rng):
    """11.6 s: a magnesium star burning overhead: an ignition puff, then a fizzing hiss with crackles and a slow flutter, fading out
    as the star burns down (CONFIG.FLARES.BURN 11 s + FADE)"""
    L = 11.6; n = int(SR * L); t = np.arange(n) / SR
    fizz = shaped_noise(n, rng, band(1800, 9000)) * (1 + 0.45 * ln(rng, n, 4)) * (1 + 0.25 * ln(rng, n, 23))
    low = bn(rng, n, 180, 700) * (1 + 0.5 * ln(rng, n, 2)) * 0.35
    crk = np.zeros(n)
    for _ in range(int(L * 45)):
        m = int(SR * 0.006); tt = np.arange(m) / SR
        c = bn(rng, m, 2000, 10000) * np.exp(-tt / 0.0012) * rng.uniform(0.2, 1.0) ** 2
        place(crk, c, rng.uniform(0, L - 0.01))
    x = fizz * 0.6 + low + crk * 1.4
    m = int(SR * 0.12); tt = np.arange(m) / SR
    place(x, bn(rng, m, 300, 2500) * np.exp(-tt / 0.03) * 2.0, 0.0)                 # the star catching
    life = np.minimum(1, t / 0.12) * np.clip((L - t) / 2.2, 0, 1) ** 1.5             # burns, then gutters out over the last 2 s
    return fade_out(x * life, 0.2)


def make_gas_alarm(rng):
    """5.6 s (4.2 s and its reverb tail): the gas alarm a sentry sounds (79_gas, 10 Dec 2026): a wooden hand rattle cranked hard (a fast train of dry clacks that
    speeds up and wavers) over a brass shell case struck as a gong, three blows, ringing out"""
    L = 4.2; n = int(SR * L)
    x = np.zeros(n)
    # rattle: clacks 18-26 a second for 3 s, each a short bright knock with a woody body
    t = 0.05
    while t < 3.1:
        m = int(SR * 0.03); tt = np.arange(m) / SR
        k = (bn(rng, m, 1200, 6000) * 0.7 + np.sin(2 * np.pi * rng.uniform(600, 900) * tt) * 0.5) * np.exp(-tt / 0.006)
        place(x, k * rng.uniform(0.6, 1.0), t)
        rate = 18 + 8 * min(1, t / 0.6) + 2 * np.sin(2 * np.pi * 1.3 * t)
        t += 1 / rate * rng.uniform(0.85, 1.15)
    # the shell-case gong: inharmonic partials, long ring, struck at 0.1, 1.2, 2.3 s
    for at in (0.1, 1.2, 2.3):
        m = int(SR * (L - at - 0.05)); tt = np.arange(m) / SR
        g = sum(a * np.sin(2 * np.pi * f * tt + rng.uniform(0, 6.28)) * np.exp(-tt / d)
                for f, a, d in ((523, 1.0, 1.4), (1162, 0.55, 0.9), (1880, 0.35, 0.6), (2790, 0.2, 0.35)))
        hit = bn(rng, int(SR * 0.02), 2000, 9000) * np.exp(-np.arange(int(SR * 0.02)) / SR / 0.003)
        place(x, g * 0.45, at); place(x, hit * 0.5, at)
    return fade_out(reverb(x, 1.4, rng, 0.35, 0.22, 200, 7000), 0.3)


# the small charge of the mines (26 Dec 2026, 81_mine)
def make_mine_fuse(rng, L):
    """L s: a safety fuse burning towards the charge: hiss and spit, slow at first, faster and higher all the way, a scream in the last second"""
    n = int(SR * L); t = np.arange(n) / SR; k = t / L
    lo = shaped_noise(n, rng, band(1400, 5200)); hi = shaped_noise(n, rng, band(3800, 11000))
    rate = 5 + 26 * k ** 2.2; flut = 0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(rate) / SR)         # the spitting: 5 a second at first, 31 at the end
    x = (lo * (1 - 0.6 * k) + hi * (0.25 + 0.9 * k)) * (0.35 + 0.65 * flut ** 2) * (1 + 0.25 * ln(rng, n, 9)) * (0.20 + 0.80 * k ** 1.3)
    at = 0.0
    while at < L - 0.03:                                               # sparks
        m = int(SR * 0.007); tt = np.arange(m) / SR
        place(x, bn(rng, m, 2200, 11000) * np.exp(-tt / 0.0013) * rng.uniform(0.6, 2.2), at)
        at += rng.uniform(0.5, 1.5) / (14 + 70 * (at / L) ** 1.5)
    x *= np.minimum(1, t / 0.08)
    return fade_out(clip(x / np.max(np.abs(x)), 1.5), 0.05)


def make_mine_blast(rng):
    """7 s: the charge in its room. A recorded detonation low and close, the pressure in a small space, its roll down 200 ft of timbered drive and back, then what comes
    down: earth in lumps and streams, a prop that cracks, sets that groan. Synthesised burst when the game's old sound pack is missing"""
    L = 7.0; n = int(SR * L); t = np.arange(n) / SR
    syn = fit(make_impact(rng, 1), n)
    c4 = stock('weapons/c4/c4_explode1.wav'); deb = [stock('weapons/debris%d.wav' % i) for i in (1, 2, 3)]
    x = syn * 0.6 + np.sin(2 * np.pi * (31 * t - 2.2 * np.minimum(t, 1.2) ** 2 * 4)) * np.exp(-t / 0.35) * 0.9
    if c4 is not None: c4 = c4[onset(c4):] * _pk(c4); x += fit(c4, n) * 0.9 + lp(fit(pitch(c4, 0.72), n), 700, 2) * 0.9
    x = reverb(x, 3.0, rng, 0.85, 0.32, 35, 900, pre=0.012, echoes=((0.19, 0.38, 700), (0.41, 0.24, 420), (0.78, 0.14, 260)))[:n]
    x = fit(x, n); x = clip(x / np.max(np.abs(x)), 1.8)
    fall = np.zeros(n)
    for i, dv in enumerate(deb):
        if dv is not None: place(fall, pitch(dv, 0.8 + 0.1 * i) * _pk(dv) * (0.5 - 0.1 * i), 0.55 + 0.7 * i)
    for _ in range(34):                                                # clods on the boards
        m = int(SR * rng.uniform(0.05, 0.16)); tt = np.arange(m) / SR; at = 0.5 + rng.exponential(1.1)
        if at < L - 0.3: place(fall, bn(rng, m, 70, 520) * np.exp(-tt / 0.03) * rng.uniform(0.04, 0.2), at)
    stream = bn(rng, n, 500, 3800) * (1 + 0.5 * ln(rng, n, 6)) * np.clip((t - 0.5) / 0.6, 0, 1) * np.exp(-np.maximum(0, t - 1.1) / 1.4) * 0.05      # loose earth running
    for at, f0, m_ in ((1.1, 210, 0.9), (2.3, 150, 1.2), (3.9, 180, 1.0)):                 # the sets groan
        m = int(SR * m_); tt = np.arange(m) / SR; f = f0 * (1 - 0.3 * tt / tt[-1])
        g = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.6 * np.sign(np.sin(2 * np.pi * rng.uniform(16, 26) * tt)))
        place(fall, bp(g, 110, 1500) * env(m, 0.08, m / SR / 3) * 0.13, at)
    m = int(SR * 0.05); place(fall, bn(rng, m, 300, 5000) * np.exp(-np.arange(m) / SR / 0.008) * 0.35, 1.02)      # a prop cracks
    y = x + fall + stream
    return fade_out(y / np.max(np.abs(y)), 1.6)


def make_mine_ring(rng):
    """6.5 s: the ears: two beating tones over a dull, shut-off rush, dying away"""
    L = 6.5; n = int(SR * L); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 3150 * t) + 0.6 * np.sin(2 * np.pi * 3163 * t + 1) + 0.28 * np.sin(2 * np.pi * 4740 * t + 2)
    x = tone * np.minimum(1, t / 0.05) * np.exp(-t / 2.1) * 0.5 + ln(rng, n, 220) * 0.16 * np.minimum(1, t / 0.2) * np.exp(-t / 1.6)
    return fade_out(x, 1.2)


# ================================================================ build all
def build():
    R = np.random.RandomState
    # 17 Nov 2026: launch, impact, engine, guns, far planes and the dive layer recorded material (rec_*; synthesised fallback).
    # Impacts: mid share >= 0.025 (was 0.06 for the pure synth): the recorded HE detonations are 74-98 % under 200 Hz themselves
    for v in range(2): add('mortar_launch_%d' % (v + 1), rec_launch(R(10 + v), v, make_launch(R(10 + v), v)), centroid=(80, 1600), low=(0.45, 20, 500), dur=(1.9, 2.6))
    # 24 Dec 2026: what comes down has no whistle any more (snd_air.py): a rushing shell for the barrage, a soft flutter for the mortars
    for v in range(4): add('shell_in_%d' % (v + 1), AIR.shell_in(320 + v, v), centroid=(300, 2600), dur=(AIR.SHELL_LEAD + 0.04, AIR.SHELL_LEAD + 0.06), late=True, tone=5)
    for v in range(4): add('bomb_in_%d' % (v + 1), AIR.bomb_in(330 + v, v), centroid=(200, 1200), dur=(AIR.BOMB_LEAD + 0.04, AIR.BOMB_LEAD + 0.06), late=True, tone=5)
    for v in range(3): add('mortar_impact_%d' % (v + 1), rec_impact(R(20 + v), v, make_impact(R(20 + v), v)), low=(0.55, 20, 200), mid=(0.025, 400, 8000), dur=(4.0, 5.0), tail=0.02)
    # 24 Dec 2026: two engines, each heard from the cockpit and from the ground, and with the throttle shut (snd_air.py). The guns are CS2's own shots (events())
    for tg, sd in (('t', 301), ('ct', 302)):
        add('engine_%s' % tg, AIR.engine(tg, sd), loop=True, centroid=(250, 1600), low=(0.35, 20, 500))
        add('engine_%s_far' % tg, AIR.engine(tg, sd, far=True), loop=True, centroid=(100, 600), low=(0.6, 20, 500))
        add('engine_%s_idle' % tg, AIR.idle(tg, sd + 4), loop=True, centroid=(250, 1800))
    add('plane_wind', AIR.wind(307), loop=True, centroid=(700, 3500))
    add('amb_wind', make_wind(R(50)), loop=True, centroid=(150, 1500))
    add('amb_barrage', make_barrage(R(51)), loop=True, low=(0.85, 15, 250), centroid=(20, 200))
    for v in range(4): add('amb_guns_%d' % (v + 1), make_far_guns(R(60 + v), v), low=(0.85, 15, 300), centroid=(20, 260))
    for v in range(3): add('amb_shell_%d' % (v + 1), make_far_shell(R(70 + v), v), low=(0.5, 15, 300), centroid=(30, 700))
    for v in range(3): add('amb_mg_%d' % (v + 1), make_mg_far(R(80 + v), v), centroid=(150, 1500))
    for v in range(3): add('amb_whistle_%d' % (v + 1), make_whistles(R(90 + v), v), centroid=(1500, 4500), high=(0.45, 2000, 8000))
    # wired 12 Nov 2026 (tools/patch_sounds.py emitters; the script's dive pool and round-start whistle); ship=False keeps a sound
    # out of the addon (written to --pending) until something plays it
    add('plane_dive', AIR.dive(308), centroid=(300, 2500), late=True)
    add('rain_tin', make_rain_tin(R(101)), loop=True, centroid=(2000, 7000), high=(0.5, 2000, 12000))
    # round 2 (18 Nov 2026): far artillery from recordings, the mine-gallery bed
    for v in range(4): add('amb_arty_%d' % (v + 1), rec_arty(R(110 + v), v), low=(0.5, 15, 300), centroid=(20, 700))
    add('amb_gallery', make_gallery(R(120)), loop=True, centroid=(30, 1500))
    add('whistle_attack', make_whistle_attack(R(102)), centroid=(1800, 4500), high=(0.5, 2000, 8000))
    # star shells (10 Dec 2026): the launch at the trench and the burning star (tools/patch_flares.py emitters, 77_flares)
    add('flare_pop', make_flare_pop(R(130)), centroid=(500, 4500), dur=(3.3, 3.5))
    add('flare_burn', make_flare_burn(R(131)), centroid=(1500, 7000), high=(0.35, 2000, 8000), dur=(11.5, 11.7))
    add('gas_alarm', make_gas_alarm(R(132)), centroid=(800, 5000), dur=(5.5, 5.7))
    add('mine_fuse', make_mine_fuse(R(140), FUSE), centroid=(2500, 9000), high=(0.4, 2000, 8000), dur=(FUSE - 0.01, FUSE + 0.01), late=True)
    add('mine_blast', make_mine_blast(R(141)), low=(0.5, 20, 250), dur=(6.9, 7.1), tail=0.005)
    add('mine_ring', make_mine_ring(R(142)), centroid=(2000, 4500), dur=(6.4, 6.6))


# ================================================================ template wav replacements (remaster step 12)
# The addon was started from CS2's addon_template, whose soundevents_addon.vsndevts names sounds/bird_01-06, interior_01 and vent_01
# (events ambient_example.*: the map never plays them, but the compiler compiles every vsnd an event names). Those wavs are Valve's
# template files (bird_01 tagged by a Valve sound designer; interior_01 carries a commercial sound-library label), so their
# redistribution terms outside CS2 are unknown. These are synthesised stand-ins with the SAME names and the same channel layout
# and roughly the same lengths, so nothing else changes: --template-wavs DIR writes DIR/sounds/<name>.wav (no events touched).
BIRD_LEN = [4.01, 3.27, 2.38, 1.02, 1.24, 1.24]       # the template files' lengths (s)


def make_bird(rng, v, dur):
    """a skylark-like song over open fields: runs of fast trilled syllables, 2.5-6.5 kHz, a weak 2nd harmonic, a light outdoor
    tail. v picks the phrase pattern (long songs for 1-3, single calls for 4-6)"""
    n = int(SR * dur); out = np.zeros(n)
    t0 = 0.04; end = dur - 0.25
    while t0 < end:
        syl = rng.uniform(0.03, 0.11) if v < 3 else rng.uniform(0.05, 0.16)
        if t0 + syl > end: break
        m = int(SR * syl); t = np.arange(m) / SR
        f0 = rng.uniform(2600, 5200); f1 = f0 * rng.uniform(0.75, 1.35)
        trill = rng.uniform(25, 70); depth = rng.uniform(150, 700)
        f = f0 + (f1 - f0) * t / syl + depth * np.sin(2 * np.pi * trill * t + rng.uniform(0, 6.28))
        ph = 2 * np.pi * np.cumsum(f) / SR
        a = np.sin(np.pi * t / syl) ** 1.5 * rng.uniform(0.5, 1.0)
        s = a * (np.sin(ph) + 0.18 * np.sin(2 * ph + 0.5))
        place(out, s, t0)
        t0 += syl + (rng.uniform(0.01, 0.05) if v < 3 else rng.uniform(0.06, 0.2))
        if v >= 3 and rng.uniform() < 0.25: t0 += rng.uniform(0.1, 0.25)
    out = hp(out, 1800, 2)
    w = reverb(out, 0.5, rng, 0.12, 0.25, lo=1500, hi=8000, pre=0.02)[:n]
    return fade_out(w, 0.2)


def make_room_tone(rng, sec):
    """stereo loop: inside a timbered dugout: low earth rumble, a faint far-off barrage pressure, a paraffin lamp's soft hiss.
    Periodic noise and whole-cycle tones only, so the file loops with no seam"""
    n = int(SR * sec); ch = []
    for c in range(2):
        r = np.random.RandomState(rng.randint(1 << 30))
        low = shaped_noise(n, r, band(25, 220, 0.4)) * 1.0
        mid = shaped_noise(n, r, band(200, 900, 0.5)) * 0.12
        hiss = shaped_noise(n, r, band(2500, 7000, 0.5)) * 0.03
        k = np.arange(n) / n
        slow = 1 + 0.25 * np.sin(2 * np.pi * 3 * k + c) + 0.15 * np.sin(2 * np.pi * 7 * k + 2 * c)   # whole cycles over the file
        ch.append(circ_lp(low * slow + mid, 900) + hiss)
    return np.stack(ch, 1)


def make_vent(rng, sec):
    """stereo loop: air drawn through a dugout's ventilation shaft: band noise with a slow periodic swell, a low duct resonance"""
    n = int(SR * sec); ch = []; k = np.arange(n) / n
    for c in range(2):
        r = np.random.RandomState(rng.randint(1 << 30))
        air = shaped_noise(n, r, band(250, 2600, 0.45))
        duct = shaped_noise(n, r, band(70, 160, 0.15)) * 0.5
        swell = 1 + 0.3 * np.sin(2 * np.pi * 2 * k + 0.7 * c) + 0.12 * np.sin(2 * np.pi * 5 * k)
        ch.append(air * swell + duct)
    return np.stack(ch, 1)


def build_template():
    R = np.random.RandomState
    for v, d in enumerate(BIRD_LEN):
        add('bird_%02d' % (v + 1), make_bird(R(200 + v), v, d), centroid=(2000, 7000), high=(0.6, 2000, 8000), dur=(d - 0.05, d + 0.05))
    add('interior_01', make_room_tone(R(210), 9.19), loop=True, centroid=(30, 400), low=(0.7, 15, 500))
    add('vent_01', make_vent(R(211), 7.43), loop=True, centroid=(300, 2000))


def main_template(out):
    """write the replacement template wavs to <out>/sounds/ and their listen-check to <out>/../template_sounds_report.json"""
    SOUNDS.clear(); build_template()
    d = os.path.join(out, 'sounds'); os.makedirs(d, exist_ok=True)
    report, bad = {}, []
    for name, (x, loop, expect, ship) in SOUNDS.items():
        row, prob = write_and_check(os.path.join(d, name + '.wav'), name, x, loop, expect)
        report[name] = row; bad += ['%s: %s' % (name, p) for p in prob]
        print('%-12s %5.2f s %d ch  peak %6.2f dB  rms %6.2f dB  centroid %5d Hz%s' % (name, row['seconds'], row['channels'], row['peak_dbfs'],
              row['rms_dbfs'], row['centroid_hz'], ('  seam %.2f %.2f %+.2f' % (row['seam_step_vs_p999'], row['seam_kink_vs_p999'], row['seam_level_db'])) if loop else ''))
    rp = os.path.join(os.path.dirname(os.path.abspath(out)), 'template_sounds_report.json')
    json.dump(dict(sounds=report, problems=bad), open(rp, 'w'), indent=1)
    if bad:
        print('\n'.join('SOUND: ' + b for b in bad)); sys.exit(1)
    print('template wavs: %d written to %s, checks clean (report %s)' % (len(report), d, rp))


# ================================================================ numeric listen-check (monsoon's)
CLICK = {'amb_gallery': 60}      # loops with sharp sounds in them on purpose (water dripping), by name: the limit for clicks()


def clicks(x):
    """how far a loop's sharpest instant above 3 kHz stands over what is usual there (played round, so the join counts too): 1 to 3 is an even sound,
    the engine loop of before 24 Dec 2026 stands at 30 (its two ticks)"""
    y = np.concatenate([x[-SR // 4:], x, x[:SR // 4]])
    h = signal.sosfiltfilt(signal.butter(4, 3000, 'highpass', fs=SR, output='sos'), y)[SR // 8:-SR // 8]
    w = int(SR * 0.025); m = np.abs(h[:len(h) // w * w]).reshape(-1, w).max(axis=1)
    return float(m.max() / (np.median(m) + 1e-6))


def tonality(x):
    """the strongest narrow line against its surroundings: a whistle or howl stands far out, rushing air does not"""
    f, p = signal.welch(x[-int(SR * 1.0):], SR, nperseg=8192); best = 0.0
    for k in np.nonzero((f > 150) & (f < 6000))[0]:
        a, b = np.searchsorted(f, [f[k] / 1.3, f[k] * 1.3]); best = max(best, p[k] / (np.mean(p[a:b]) + 1e-15))
    return float(best)


def analyse(name, x, loop, expect):
    mono = x if x.ndim == 1 else x.mean(axis=1)
    n = len(mono); prob = []
    peak = float(np.max(np.abs(x))); rms = float(np.sqrt(np.mean(mono ** 2)))
    spec = np.abs(np.fft.rfft(mono * np.hanning(n))) ** 2; f = np.fft.rfftfreq(n, 1.0 / SR)
    tot = spec.sum() + 1e-20
    cen = float((spec * f).sum() / tot)
    share = lambda lo, hi: float(spec[(f >= lo) & (f < hi)].sum() / tot)
    row = dict(seconds=round(n / SR, 3), channels=1 if x.ndim == 1 else 2, peak_dbfs=round(20 * np.log10(peak + 1e-12), 2),
               rms_dbfs=round(20 * np.log10(rms + 1e-12), 2), crest_db=round(20 * np.log10(peak / (rms + 1e-12)), 1), centroid_hz=round(cen),
               bands=dict(sub_120=round(share(0, 120), 3), low_500=round(share(120, 500), 3), mid_2k=round(share(500, 2000), 3),
                          high_8k=round(share(2000, 8000), 3), air=round(share(8000, 22050), 3)),
               dc=round(float(abs(np.mean(mono))), 5), loop=loop)
    if peak > 0.99: prob.append('clips (peak %.3f)' % peak)
    if peak < 0.5: prob.append('too quiet (peak %.3f)' % peak)
    if abs(np.mean(mono)) > 0.01: prob.append('dc offset %.4f' % np.mean(mono))
    if rms < 10 ** (-40 / 20): prob.append('rms %.1f dBFS: nearly silent' % row['rms_dbfs'])
    if loop:
        ch = x[:, None] if x.ndim == 1 else x
        worst = 0.0; worst2 = 0.0
        for c in range(ch.shape[1]):
            y = ch[:, c]; d = np.abs(np.diff(y))
            seam = abs(y[0] - y[-1])
            worst = max(worst, seam / (float(np.percentile(d, 99.9)) + 1e-9))
            dd = np.abs(np.diff(y, 2)); k = abs((y[1] - y[0]) - (y[0] - y[-1]))
            worst2 = max(worst2, k / (float(np.percentile(dd, 99.9)) + 1e-9))
        a = np.sqrt(np.mean(mono[:SR // 4] ** 2)); b = np.sqrt(np.mean(mono[-SR // 4:] ** 2))
        row.update(seam_step_vs_p999=round(worst, 3), seam_kink_vs_p999=round(worst2, 3), seam_level_db=round(20 * np.log10((a + 1e-9) / (b + 1e-9)), 2))
        if worst > 1.0: prob.append('loop seam step %.2f x the 99.9th percentile sample step: it would click' % worst)
        if worst2 > 1.5: prob.append('loop seam slope kink %.2f x' % worst2)
        if min(a, b) < 0.25 * rms: prob.append('level dips at the loop seam')
        row['click'] = round(max(clicks(ch[:, c]) for c in range(ch.shape[1])), 1)
        if row['click'] > CLICK.get(name, 5): prob.append('a click in the loop: %.0f x the usual peak above 3 kHz' % row['click'])
    else:
        head = float(np.max(np.abs(mono[:8]))); tail = float(np.max(np.abs(mono[-64:])))
        row.update(start_abs=round(head, 4), end_abs=round(tail, 4))
        if head > 0.05: prob.append('starts with a step (%.3f)' % head)
        if tail > 0.02: prob.append('ends with a step (%.3f)' % tail)
    if 'centroid' in expect and not (expect['centroid'][0] <= cen <= expect['centroid'][1]):
        prob.append('spectral centroid %.0f Hz outside %s' % (cen, expect['centroid']))
    for key in ('low', 'high', 'mid'):
        if key in expect:
            frac, lo, hi = expect[key]
            if share(lo, hi) < frac: prob.append('only %.2f of the energy in %d-%d Hz (want >= %.2f)' % (share(lo, hi), lo, hi, frac))
    if 'dur' in expect and not (expect['dur'][0] <= n / SR <= expect['dur'][1]):
        prob.append('length %.2f s outside %s' % (n / SR, expect['dur']))
    if 'tone' in expect:
        row['tone'] = round(tonality(mono), 1)
        if row['tone'] > expect['tone']: prob.append('a line stands %.1f x over its surroundings: it whistles' % row['tone'])
    if expect.get('late'):
        q = np.sqrt(np.mean(mono[-n // 4:] ** 2)) / (np.sqrt(np.mean(mono[:n // 4] ** 2)) + 1e-9)
        row['late_ratio'] = round(float(q), 1)
        if q < 3: prob.append('does not swell toward the end (%.1f x)' % q)
    if 'tail' in expect:
        i = int(2.0 * SR); lvl = float(np.sqrt(np.mean(mono[i:i + SR // 4] ** 2))) if n > i + SR // 4 else 0.0
        row['rms_at_2s'] = round(lvl, 4)
        if lvl < expect['tail']: prob.append('tail too short (rms %.4f at 2 s)' % lvl)
    return row, prob


# ================================================================ events
def files(stem, n=None):
    return ['%s/%s.vsnd' % (SUB, stem)] if n is None else ['%s/%s_%d.vsnd' % (SUB, stem, i + 1) for i in range(n)]


def spread(pitch):
    """a random pitch as csgo_mega wants it. Its stack ADDS a random number between pitch_random_min and _max to pitch (read from CS2's
    soundstacks_csgo_mega.vsndstck, 24 Dec 2026: pitch_random_add), so 5 % either way is -0.05 .. 0.05. We wrote factors (0.95 .. 1.05) until then:
    everything with a random pitch, whistles, bursts and aircraft guns alike, played about an octave up and twice as fast"""
    lo, hi = pitch
    assert 0.5 < lo <= hi < 1.5, pitch
    return ['pitch_random_min = %.3f' % (lo - 1), 'pitch_random_max = %.3f' % (hi - 1)]


def ev3d(name, fl, volume, pts, pitch=None, extra=(), base=1.0):
    lines = ['type = "csgo_mega"', 'volume = %.2f' % volume, 'pitch = %.2f' % base, 'use_time_volume_mapping_curve = false']
    if len(fl) == 1: lines.append('vsnd_files_track_01 = "%s"' % fl[0])
    else: lines += ['vsnd_files_track_01 =', '['] + ['\t"%s",' % f for f in fl] + [']']
    if pitch: lines += spread(pitch)
    lines += list(extra) + ['distance_volume_mapping_curve ='] + E.curve(pts)
    return E._event(name, lines)


def ev_loop(name, fl, volume):
    return E._event(name, ['base = "amb.looping.stereo.base"', 'volume = %.2f' % volume, 'vsnd_files_track_01 = "%s"' % fl[0]])


# the distant front and the far guns are played at twice their file's pitch on purpose: that is how skink52 heard them and called them good (24 Dec 2026)
HEARD = 2.0
# launch and burst were heard at twice their pitch too and called okay: a third over the recording keeps them familiar and gives them weight back (1.0 = as recorded)
BURST = 1.35


def ev_rand(name, fl, volume, rmin, rmax, imin, imax, pitch=(0.96, 1.04), base=1.0):
    return E._event(name, ['base = "amb.intermittent.randomAroundPlayer.base"', 'volume = %.2f' % volume, 'pitch = %.2f' % base,
                           'randomize_position_min_radius = %.1f' % rmin, 'randomize_position_max_radius = %.1f' % rmax,
                           'retrigger_interval_min = %.1f' % imin, 'retrigger_interval_max = %.1f' % imax] + spread(pitch) +
                          ['vsnd_files_track_01 =', '['] + ['\t"%s",' % f for f in fl] + [']'])


def fine_curve(pts):
    """E.curve with three decimals: a fade's times are parts of a second"""
    out = ['\t\t[']
    for x, v in pts: out += ['\t\t\t[', '\t\t\t\t%.3f, %.3f, 0.0, 0.0,' % (x, v), '\t\t\t\t2.0, 3.0,', '\t\t\t],']
    return out + ['\t\t]']


def ev_mega(name, fl, volume, pts, curves=(), kids=(), base=None, **keys):
    """a csgo_mega event with any of its keys. curves: {key: points}; kids: events started with it; base: take the rest from that event"""
    val = lambda v: 'true' if v is True else 'false' if v is False else '"%s"' % v if isinstance(v, str) else '%.3f' % v
    lines = ['base = "%s"' % base] if base else ['type = "csgo_mega"', 'preload_vsnds = true']
    lines += ['volume = %.3f' % volume] + ['%s = %s' % (k, val(v)) for k, v in keys.items()]
    if fl: lines += ['vsnd_files_track_01 =', '['] + ['\t"%s",' % f for f in fl] + [']']
    if kids: lines += ['enable_child_events = true', 'soundevent_01 =', '['] + ['\t"%s",' % k for k in kids] + [']']
    if pts: lines += ['distance_volume_mapping_curve ='] + fine_curve(pts)
    for k, p in dict(curves).items(): lines += ['use_%s = true' % k, k + ' ='] + fine_curve(p)
    return E._event(name, lines)


def far(r, full=0.1, mid=0.35, midv=0.5):
    return [(0, 1), (r * full, 1), (r * mid, midv), (r * 0.7, midv * 0.36), (r, 0)]


AMB_KIDS = ['tw.amb.wind', 'tw.amb.barrage', 'tw.amb.guns', 'tw.amb.arty', 'tw.amb.shells', 'tw.amb.mg', 'tw.amb.whistles', 'tw.amb.planes',
            'tw.amb.crows', 'tw.amb.rifles', 'tw.amb.whiz']
# round 2 (18 Nov 2026): one soundscape per place (env_soundscape in make_map.py): the wood and the mine galleries
WOODS_KIDS = ['tw.amb.leaves', 'tw.amb.crows', 'tw.amb.arty_far', 'tw.amb.planes', 'tw.amb.rifles']
GALLERY_KIDS = ['tw.amb.gallery_bed', 'tw.amb.arty_earth', 'tw.amb.mine_drips']
MINE_HALL_KIDS = ['tw.amb.gallery_bed', 'tw.amb.mine_pump', 'tw.amb.mine_drips', 'tw.amb.arty_earth']      # 24 Dec 2026: the hall of the new mines (stage 9w_mine)
CONTRACT = ['tw.mortar_launch', 'tw.mortar_whistle', 'tw.shell_incoming', 'tw.plane_gun_ct', 'tw.plane_wind_0', 'tw.plane_engine_t_3', 'tw.plane_engine_ct_3', 'tw.plane_engine_far_t_3', 'tw.plane_engine_far_ct_3', 'tw.mortar_impact', 'tw.plane_engine', 'tw.plane_gun', 'tw.amb.front', 'tw.amb.woods', 'tw.amb.gallery',
            'tw.whistle_attack', 'tw.plane_dive', 'tw.amb.rain_tin', 'tw.amb.rain', 'tw.flare_pop', 'tw.flare_burn', 'tw.gas_alarm',
            'tw.gunflash_boom', 'tw.mine_fuse', 'tw.mine_blast', 'tw.mine_ring', 'tw.mine_out_ct', 'tw.mine_out_t']
FUSE = 10.0             # = CONFIG.MINE.CHARGE.FUSE (check_events compares): the hiss must end with the blast
# rain swells and dies away; and 250 s after its start (CONFIG.RAIN.LASTS is 240 at most) it dies by itself, or a round restart in the rain leaves it playing with nobody to stop it
RAINFADE = {'time_volume_mapping_curve': [(0, 0), (2.5, 1)], 'fadetime_volume_mapping_curve': [(0, 1), (3.5, 0)]}
RAIN_H = 15000.0        # = tools/patch_sounds.py RAIN_H (check_events compares)
FLAT = [(0, 1), (20000, 1)]     # heard everywhere at full level (csgo_mega with a flat distance curve: cs2-gotchas "play everywhere")


# ================================================================ in the air and coming down (24 Dec 2026)
# Two layers per sound, told apart by distance: the cockpit layer (whoever flies it: the chase camera hangs 380 to 440 u behind) is plain stereo, no
# panning, no Doppler, so it can't crackle as the camera and the aircraft move past each other; the ground layer is placed in the world with Doppler.
NEAR = [(0, 1), (650, 1), (1000, 0.55), (1500, 0.15), (1900, 0)]
STEREO = {'distance_unfiltered_stereo_mapping_curve': [(0, 1), (650, 1), (1000, 0)]}
FARUP = [(0, 0), (500, 0), (900, 0.55), (1300, 1), (2600, 0.62), (4500, 0.26), (6200, 0.09), (7500, 0)]
FADE_IN = [(0, 0), (0.12, 0.42), (0.28, 0.80), (0.45, 1)]          # equal power, so a change of revs is a slide and not a dip
FADE_OUT = [(0, 1), (0.17, 0.80), (0.33, 0.42), (0.45, 0)]
LIFE = 20.0            # s: a loop nobody renews dies by itself (60_air renews every ENGINE.RENEW): nothing drones on after a round restart or a map reload
# the revs in steps: band 0 = throttle shut (its own loop), 1..5 = pitch and level of the engine at speed (60_air engineBand)
BANDS = [(1.00, 0.62), (0.86, 0.74), (0.93, 0.82), (1.00, 0.89), (1.075, 0.95), (1.155, 1.0)]
WINDS = [(0.80, 0.26), (0.94, 0.45), (1.08, 0.72), (1.24, 1.0)]    # by airspeed
STOCK_W = 'sounds/weapons/'


def air_events():
    ev = []
    loop = dict(mixgroup='Weapons', reverb_wet=0.0, occlusion_intensity=0.0, self_destruct_time=LIFE, block_matching_events=False)
    fades = {'time_volume_mapping_curve': FADE_IN, 'fadetime_volume_mapping_curve': FADE_OUT}
    for tg in ('t', 'ct'):
        for b, (p, v) in enumerate(BANDS):
            f = files('engine_%s%s' % (tg, '_idle' if b == 0 else '')); g = files('engine_%s%s' % (tg, '_idle' if b == 0 else '_far'))
            ev.append(ev_mega('tw.plane_engine_%s_%d' % (tg, b), f, ENGINE_VOL * v, NEAR, {**fades, **STEREO}, pitch=p, **loop))
            ev.append(ev_mega('tw.plane_engine_far_%s_%d' % (tg, b), g, ENGINE_FAR_VOL * v, FARUP, fades, pitch=p, use_doppler=True, **loop))
    for b, (p, v) in enumerate(WINDS):
        ev.append(ev_mega('tw.plane_wind_%d' % b, files('plane_wind'), WIND_VOL * v, NEAR, {**fades, **STEREO}, pitch=p, **loop))
    ev.append(ev_mega('tw.plane_engine', files('engine_t'), ENGINE_VOL, NEAR, {**fades, **STEREO}, kids=(), pitch=1.0, **loop))      # the old name, for a map from before
    # the guns: CS2's own Negev (Dr.I) and M249 (SPAD) by reference. One event a round of the script (10.7 a second), and each brings a second report a few
    # hundredths later: two guns side by side, about 640 rounds a minute each. instance_limit 1 per aircraft: each round cuts the tail of the one before (CS2's
    # own way with its machine guns), so nothing piles up and only the last round of a burst rings out
    shot = dict(reverb_wet=0.0, occlusion_intensity=0.0, use_fadetime_volume_mapping_curve=False, instance_limit=1.0, block_matching_events=False,
                block_match_entity=False, block_duration=0.0, block_distance=0.0)
    GUNS = {'': ('t', [STOCK_W + 'negev/negev_0%d.vsnd' % i for i in (1, 2)], 0.90, 1.00, STOCK_W + 'negev/negev-1-distant.vsnd', 0.90, 1.0, 0.047),
            '_ct': ('ct', [STOCK_W + 'm249/m249_0%d.vsnd' % i for i in (1, 2, 3)], 0.96, 1.12, STOCK_W + 'm249/m249-1-distant.vsnd', 0.97, 1.0, 0.036)}
    for sfx, (tg, near, np_, nv, dist, dp, dv, gap) in GUNS.items():
        n = 'tw.plane_gun' + sfx
        near_c = [(0, 1), (650, 1), (1100, 0.62), (1800, 0.22), (2500, 0)]; jit = dict(pitch_random_min=-0.015, pitch_random_max=0.015, volume_random_min=-0.08, volume_random_max=0.0)
        ev.append(ev_mega(n, near, GUN_VOL * nv, near_c, STEREO, kids=(n + '_b', n + '_far', n + '_far_b'), pitch=np_, mixgroup='Weapons', **jit, **shot))
        ev.append(ev_mega(n + '_b', near, GUN_VOL * nv * 0.86, near_c, STEREO, pitch=np_ * 1.035, delay=gap, mixgroup='Weapons', **jit, **shot))
        ev.append(ev_mega(n + '_far', [dist], GUN_FAR_VOL * dv, FARUP, pitch=dp, mixgroup='WeaponsDistant', **jit, **shot))
        ev.append(ev_mega(n + '_far_b', [dist], GUN_FAR_VOL * dv * 0.86, FARUP, pitch=dp * 1.035, delay=gap, mixgroup='WeaponsDistant', **jit, **shot))
    ev.append(ev_mega('tw.plane_dive', files('plane_dive'), DIVE_VOL, [(0, 1), (900, 1), (2500, 0.5), (5000, 0)], STEREO, mixgroup='Weapons', reverb_wet=0.0,
                      use_fadetime_volume_mapping_curve=False))
    # what comes down: started LEAD seconds before the burst, over the place it will land (70_mortar); it ends with the burst. The heavy shell is for everybody
    # near; the mortar bomb is quiet and only its target hears it
    one = dict(mixgroup='Explosions', reverb_wet=0.4, occlusion_intensity=0.0, use_fadetime_volume_mapping_curve=False, pitch_random_min=-0.012, pitch_random_max=0.012)
    ev.append(ev_mega('tw.shell_incoming', files('shell_in', 4), SHELL_VOL, [(0, 1), (900, 1), (2200, 0.42), (4000, 0)], **one))
    ev.append(ev_mega('tw.mortar_whistle', files('bomb_in', 4), BOMB_VOL, [(0, 1), (500, 1), (1100, 0.40), (1900, 0)], **one))     # the old name: the map's twelve emitters carry it
    return ev


# set from a mix of the staged events by listener distance (render.py in the build notes): cockpit engine -18, guns -11, burst -9, heavy shell -15, bomb -22 dB
ENGINE_VOL, ENGINE_FAR_VOL, WIND_VOL, GUN_VOL, GUN_FAR_VOL, DIVE_VOL, SHELL_VOL, BOMB_VOL = 0.75, 0.60, 0.55, 1.0, 1.0, 0.7, 1.0, 0.65


def events():
    ev = []
    ev.append(ev3d('tw.mortar_launch', files('mortar_launch', 2), 1.0, [(0, 1), (700, 1), (2200, 0.45), (4500, 0)], pitch=(0.95, 1.05), base=BURST))
    ev += air_events()
    ev.append(ev3d('tw.mortar_impact', files('mortar_impact', 3), 1.0, [(0, 1), (1200, 1), (3800, 0.55), (7000, 0.22), (9000, 0)], pitch=(0.94, 1.05), base=BURST))
    # wired 12 Nov 2026: the round-start whistle (flat, one emitter), the dive (3D, the script's pool of 4 emitters on the aircraft),
    # rain on the shelters' tin (3D loop inside each of the 6 dressing-station shelters, started / stopped with the rain relay)
    ev.append(ev3d('tw.whistle_attack', files('whistle_attack'), 0.60, FLAT,
                   extra=('use_distance_unfiltered_stereo_mapping_curve = true', 'distance_unfiltered_stereo_mapping_curve =') + tuple(E.curve(FLAT))))
    # star shells (10 Dec 2026): the pop at the trench it is fired from; the burn follows the star (sourceEntityName tw_flare_N), 560-780 u
    # up, so its curve must still carry to the ground under it
    ev.append(ev3d('tw.flare_pop', files('flare_pop'), 0.80, [(0, 1), (500, 1), (1800, 0.4), (3500, 0)], pitch=(0.93, 1.06)))
    ev.append(ev3d('tw.flare_burn', files('flare_burn'), 0.65, [(0, 1), (600, 1), (1200, 0.45), (2000, 0)], pitch=(0.95, 1.05)))
    # gas shells (10 Dec 2026): the alarm at the cloud (tw_gas_snd_N, started at the burst); the men near it must hear it
    ev.append(ev3d('tw.gas_alarm', files('gas_alarm'), 0.85, [(0, 1), (600, 1), (1400, 0.5), (2500, 0)], pitch=(0.96, 1.04)))
    # the small charge (26 Dec 2026, 81_mine). The ring's emitter stands 120 u under the floor: a man within some 350 u of the room is inside its flat part, the ground above is past its end.
    # The shouts are the game's own agent lines for a bomb about to go (chosen by their names, not listened to)
    ev.append(ev3d('tw.mine_fuse', files('mine_fuse'), 0.80, [(0, 1), (220, 1), (450, 0.5), (900, 0)]))
    ev.append(ev3d('tw.mine_blast', files('mine_blast'), 1.0, [(0, 1), (900, 1), (1700, 0.45), (3200, 0)]))
    ev.append(ev3d('tw.mine_ring', files('mine_ring'), 0.45, [(0, 1), (400, 1), (500, 0)],
                   extra=('use_distance_unfiltered_stereo_mapping_curve = true', 'distance_unfiltered_stereo_mapping_curve =') + tuple(E.curve(FLAT))))
    for tg, v, nr in (('ct', 'sas', range(1, 11)), ('t', 'gsg9', range(1, 8))):
        ev.append(ev3d('tw.mine_out_' + tg, ['sounds/vo/agents/%s/ct_bombexploding%02d.vsnd' % (v, i) for i in nr], 0.9, [(0, 1), (400, 1), (800, 0.45), (1400, 0)]))
    # rain is not to be heard in the mines (24 Dec 2026: at 900 u the beds came through at half level down there). An emitter far overhead turns its distance
    # curve into a curve of height: RAIN_H up, the 63 u between -115 and -178 take it from full to nothing over some 1800 u of ground (the deepest crater's floor
    # is at -180, eyes at -116; eyes in the galleries -188 and lower). Pilots over 600 to 900 u hear their engine instead. The tin likewise, 600 u over its roof
    ev.append(ev_mega('tw.amb.rain_tin', files('rain_tin'), 0.55, [(0, 0), (470, 0), (540, 1), (625, 1), (660, 0.35), (700, 0)], RAINFADE, mixgroup='Amb_Common', self_destruct_time=250.0))
    ev.append(ev_mega('tw.amb.rain', ['sounds/ambient/common/water/rain_exterior.vsnd'], 0.18,
                      [(0, 0), (RAIN_H - 900, 0), (RAIN_H - 500, 1), (RAIN_H + 115, 1), (RAIN_H + 150, 0.45), (RAIN_H + 178, 0)],
                      {'distance_unfiltered_stereo_mapping_curve': FLAT, **RAINFADE}, mixgroup='Amb_Common', self_destruct_time=250.0))                                     # stock loop
    # distant gun flashes (11 Dec 2026): the side's rumble (tw_gunflash_snd_<ct|t>, 6800 u behind its lines), started by the script a
    # second after a ripple of flashes; carried over the whole battlefield, quiet
    ev.append(ev3d('tw.gunflash_boom', files('amb_guns', 4), 0.55, [(0, 1), (6000, 1), (11000, 0.6), (16000, 0.3), (20000, 0)], pitch=(0.88, 1.0), base=HEARD))
    ev.append(ev3d('tw.ambient_blast', files('mortar_impact', 3), 0.85, [(0, 1), (1200, 1), (3800, 0.5), (7000, 0.2), (9000, 0)], pitch=(0.92, 1.04), base=BURST))
    ev.append(E._event('tw.amb.front', ['base = "amb.soundscapeParent.base"', 'enable_child_events = true', 'soundevent_01 =', '['] +
                       ['\t"%s",' % k for k in AMB_KIDS] + [']']))
    ev.append(ev_loop('tw.amb.wind', files('amb_wind'), 0.40))
    ev.append(ev_loop('tw.amb.barrage', files('amb_barrage'), 0.50))
    ev.append(ev_rand('tw.amb.guns', files('amb_guns', 4), 0.80, 3500, 7000, 5.0, 16.0, (0.92, 1.05), HEARD))
    ev.append(ev_rand('tw.amb.arty', files('amb_arty', 4), 0.85, 2500, 6500, 4.0, 12.0, (0.92, 1.05), HEARD))
    ev.append(ev_rand('tw.amb.shells', files('amb_shell', 3), 0.75, 1500, 4500, 5.0, 16.0, (0.93, 1.05), HEARD))     # closer and busier (round 2)
    ev.append(ev_rand('tw.amb.mg', files('amb_mg', 3), 0.50, 1500, 4500, 4.0, 14.0, (0.95, 1.05), HEARD))
    ev.append(E._event('tw.amb.woods', ['base = "amb.soundscapeParent.base"', 'enable_child_events = true', 'soundevent_01 =', '['] +
                       ['	"%s",' % k for k in WOODS_KIDS] + [']']))
    ev.append(ev_loop('tw.amb.leaves', files('amb_wind'), 0.55))
    ev.append(ev_rand('tw.amb.arty_far', files('amb_arty', 4), 0.50, 4000, 8000, 6.0, 18.0, (0.90, 1.0), HEARD))
    ev.append(E._event('tw.amb.gallery', ['base = "amb.soundscapeParent.base"', 'enable_child_events = true', 'soundevent_01 =', '['] +
                       ['	"%s",' % k for k in GALLERY_KIDS] + [']']))
    ev.append(ev_loop('tw.amb.gallery_bed', files('amb_gallery'), 0.70))
    ev.append(E._event('tw.amb.mine_hall', ['base = "amb.soundscapeParent.base"', 'enable_child_events = true', 'soundevent_01 =', '['] +
                       ['\t"%s",' % k for k in MINE_HALL_KIDS] + [']']))
    ev.append(ev_loop('tw.amb.mine_pump', ['sounds/ambient/common/machines/generator_crude_lp.vsnd'], 0.20))                    # the oil engine of the pump (CS2's own sound)
    ev.append(ev_rand('tw.amb.mine_drips', ['sounds/ambient/common/water/drip_0%d.vsnd' % i for i in (2, 3, 5)], 0.35, 120, 480, 2.0, 7.0, (0.85, 1.05)))
    ev.append(ev_rand('tw.amb.arty_earth', files('amb_arty', 4), 0.35, 300, 1200, 8.0, 24.0, (0.70, 0.82)))   # felt through the earth
    ev.append(ev_rand('tw.amb.whistles', files('amb_whistle', 3), 0.32, 2500, 5500, 40.0, 110.0, (0.97, 1.03)))
    ev.append(ev_rand('tw.amb.planes', ['sounds/ambient/cbble/biplane_0%d.vsnd' % i for i in (1, 2, 3)], 1.0, 2500, 6000, 45.0, 110.0, (0.97, 1.03)))
    # stock files, as before (the game's pak01; not checked offline)
    ev.append(ev_rand('tw.amb.crows', ['sounds/ambient/common/animal/crows_%02d.vsnd' % i for i in range(1, 11)], 0.5, 800, 2000, 14.0, 40.0))
    ev.append(ev_rand('tw.amb.rifles', ['sounds/weapons/ssg08/ssg08_distant.vsnd', 'sounds/weapons/awp/awp_distant.vsnd',
                                        'sounds/weapons/g3sg1/g3sg1_distant_01.vsnd', 'sounds/weapons/scar20/scar20_distant_02.vsnd'], 0.55, 1200, 4200, 0.5, 3.5, base=HEARD))
    ev.append(ev_rand('tw.amb.whiz', ['sounds/weapons/fx/nearmiss/bulletby_subsonic_0%d.vsnd' % i for i in range(1, 6)], 0.35, 60, 300, 9.0, 30.0))
    return ev


LEGACY = re.compile(r'(\{)[ \t]*// ---- mg_trenchwarfare \(generated by tools/sounds\.py\) ----\n.*?\t// ---- end mg_trenchwarfare ----\n', re.S)


def check_events(text, shipped):
    prob = []
    for f in re.findall(r'"(%s/[^"]+)\.vsnd"' % SUB, text):
        if f.split('/')[-1] not in shipped: prob.append('event names a missing sound: %s' % f)
    names = set(E.event_names(E.body_of(text, TAG)))
    prob += ['contract event missing: %s' % w for w in CONTRACT if w not in names]
    prob += ['soundscape child not defined: %s' % k for k in AMB_KIDS + WOODS_KIDS + GALLERY_KIDS if k not in names]
    ps = open(os.path.join(HERE, 'patch_sounds.py'), encoding='utf-8').read(); m = re.search(r'^RAIN_H = ([\d.]+)', ps, re.M)
    if not m or float(m.group(1)) != RAIN_H: prob.append('RAIN_H is not the one in patch_sounds.py: the rain would be heard at the wrong height')
    cf = open(os.path.join(HERE, '..', 'src', 'modules', '00_config.js'), encoding='utf-8').read(); m = re.search(r'INCOMING: \{ MORTAR: ([\d.]+), HEAVY: ([\d.]+)', cf)
    if not m or (float(m.group(1)), float(m.group(2))) != (AIR.BOMB_LEAD, AIR.SHELL_LEAD): prob.append('CONFIG.INCOMING is not snd_air BOMB_LEAD / SHELL_LEAD: sound and burst would not meet')
    m = re.search(r'CHARGE: \{ FUSE: ([\d.]+)', cf)
    if not m or float(m.group(1)) != FUSE: prob.append('CONFIG.MINE.CHARGE.FUSE is not FUSE here: the hiss would not end with the blast')
    used = set(re.findall(r'%s/([^"]+)\.vsnd' % SUB, text))
    prob += ['sound shipped but used by no event: %s' % s for s in shipped if s not in used]
    for o, c in ('{}', '[]'):
        if text.count(o) != text.count(c): prob.append('unbalanced %s%s' % (o, c))
    if len(re.findall(r'// ---- %s sound events' % TAG, text)) != 1 or 'generated by tools/sounds.py' in text:
        prob.append('the file does not hold exactly one %s block' % TAG)
    return prob, sorted(names)


def write_and_check(path, name, x, loop, expect):
    open(path, 'wb').write(wav_bytes(x, loop))
    raw = open(path, 'rb').read()
    i = 12; seen = []
    while raw[i:i + 4] != b'data':
        seen.append(raw[i:i + 4]); i += 8 + struct.unpack('<I', raw[i + 4:i + 8])[0]
    y = np.frombuffer(raw[i + 8:i + 8 + struct.unpack('<I', raw[i + 4:i + 8])[0]], '<i2').astype(float) / 32767.0
    if x.ndim == 2: y = y.reshape(-1, 2)
    assert len(y) == len(x), name
    if loop: assert b'smpl' in seen and b'cue ' in seen, name + ': loop markers missing'
    return analyse(name, y, loop, expect)


def main(argv):
    if '--template-wavs' in argv:
        return main_template(argv[argv.index('--template-wavs') + 1])
    args = [a for a in argv if not a.startswith('--')]
    if len(args) < 2: sys.exit(__doc__)
    out, template = args[0], args[1]
    pend = os.path.join(HERE, '..', 'out', 'step8', 'pending_sounds')
    if '--pending' in argv: pend = argv[argv.index('--pending') + 1]; args = [a for a in args if a != pend]
    d = os.path.join(out, 'sounds', 'tw'); os.makedirs(d, exist_ok=True); os.makedirs(pend, exist_ok=True)
    build()
    shipped = [k for k, v in SOUNDS.items() if v[3]]
    for f in os.listdir(d):                              # no stale wavs from an older build in OUR staging folder
        if f.endswith('.wav') and f[:-4] not in shipped: os.remove(os.path.join(d, f))
    report, bad = {}, []
    for name, (x, loop, expect, ship) in SOUNDS.items():
        row, prob = write_and_check(os.path.join(d if ship else pend, name + '.wav'), name, x, loop, expect)
        row['shipped'] = ship
        report[name] = row
        bad += ['%s: %s' % (name, p) for p in prob]
    sev = os.path.join(out, 'soundevents'); os.makedirs(sev, exist_ok=True)
    dst = os.path.join(sev, 'soundevents_addon.vsndevts')
    base = open(template, encoding='utf-8').read()
    base = LEGACY.sub(r'\1\n', base)                     # the tw1-tw35 block had its own markers (on the root brace line)
    text = E.merge(base, E.wrap(events()), TAG)
    open(dst, 'w', newline='\n', encoding='utf-8').write(text)
    eprob, names = check_events(text, shipped)
    bad += eprob
    rp = os.path.join(HERE, '..', 'out', 'sounds_report.json')
    json.dump(dict(sounds=report, events=names, problems=bad), open(rp, 'w'), indent=1)
    print('%-17s %5s %2s %7s %7s %5s %8s  %-26s %s' % ('sound', 'sec', 'ch', 'peak dB', 'rms dB', 'crest', 'centroid', 'sub/low/mid/high/air', 'loop seam (step, kink, level dB)'))
    for name, r in report.items():
        b = r['bands']
        seam = '   seam %.2f %.2f %+.2f' % (r['seam_step_vs_p999'], r['seam_kink_vs_p999'], r['seam_level_db']) if r['loop'] else ''
        print('%-17s %5.2f %2d %7.2f %7.2f %5.1f %8d  %.2f/%.2f/%.2f/%.2f/%.2f%s%s' % (name, r['seconds'], r['channels'], r['peak_dbfs'], r['rms_dbfs'],
              r['crest_db'], r['centroid_hz'], b['sub_120'], b['low_500'], b['mid_2k'], b['high_8k'], b['air'], seam, '' if r['shipped'] else '   (pending)'))
    print('sounds: %d wavs shipped + %d pending, %d events (%s) -> %s' % (len(shipped), len(SOUNDS) - len(shipped), len(names), TAG, dst))
    if bad and '--no-check' not in argv:
        print('\n'.join('SOUND: ' + b for b in bad)); sys.exit(1)
    print('sound checks: clean' if not bad else 'sound checks: %d problems (ignored)' % len(bad))


if __name__ == '__main__':
    main(sys.argv[1:])
