"""snd_stock.py: recorded layers for mg_monsoon's sounds (overhaul 2), read from the stock CS:GO install on this PC.

The helicopter / gun recipes in snd_heli.py layer real recordings from CS:GO's own csgo/pak01 VPK (Danger Zone helicopter loops,
helicopter passes, the .50 cal, M249 / Negev / AK-47 / AWP reports, missile passes) under synthesised parts. Valve content inside a
Valve-game addon, the same arrangement as trenchwarfare-cs2/tools/sounds.py (17 Nov 2026): nothing is committed to git, the wavs are
read from the install at build time and only the mixed result lands in out/addon/sounds/mv. Without the VPK (another PC) stock()
returns None and every recipe falls back to its synthesised version (the build still passes its checks).

Also the periodic-signal helpers the loops need (FFT-domain filters and envelopes that keep a loop seamless).
"""
import io, os, sys
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SR = 44100
STOCK_VPK = os.environ.get('MV_STOCK_VPK', 'C:/source1/links/csgo/pak01')
_VPK = {}
USED = []          # stock paths actually read this run (sounds_report.json "stock")


def available():
    return _dir() is not None


def _dir():
    if 'dir' not in _VPK:
        try:
            import vpkdir
            _VPK['dir'] = vpkdir.read_dir(STOCK_VPK + '_dir.vpk')
        except Exception as e:
            print('sounds: stock VPK not readable (%s): synthesised fallbacks' % e); _VPK['dir'] = None
    return _VPK['dir']


def stock(path, start=0.0, dur=None, mono=True):
    """a stock recording (path under sound/) as float at SR, cut to [start, start + dur] s; None when the VPK or file is missing"""
    d = _dir()
    key = 'sound/' + path
    if not d or key not in d: return None
    ai, off, ln, pre = d[key][:4]
    data = pre
    if ln:
        with open(STOCK_VPK + '_%03d.vpk' % ai, 'rb') as f: f.seek(off); data = pre + f.read(ln)
    import warnings
    from scipy.io import wavfile
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')                    # cue / smpl chunks: "chunk not understood"
        sr, x = wavfile.read(io.BytesIO(data))
    x = x.astype(float) / (32768.0 if x.dtype.kind == 'i' else 1.0)
    if x.ndim > 1 and mono: x = x.mean(axis=1)
    if sr != SR:
        from math import gcd
        g = gcd(SR, sr); x = signal.resample_poly(x, SR // g, sr // g, axis=0)
    i0 = int(start * SR); x = x[i0:] if dur is None else x[i0:i0 + int(dur * SR)]
    if path not in USED: USED.append(path)
    return x - np.mean(x, axis=0)


# ---------------------------------------------------------------- one-shot helpers
def onset(x, thr=0.25):
    """index of the first sample above thr x the peak (the transient)"""
    a = np.abs(x); return int(np.argmax(a > thr * a.max()))


def pk(x):
    return 1.0 / (np.max(np.abs(x)) + 1e-9)


def pitch(x, ratio):
    """varispeed by ratio (> 1 higher and shorter)"""
    pos = np.arange(0, len(x) - 1, ratio); return np.interp(pos, np.arange(len(x)), x)


def fit(x, n):
    y = np.zeros(n); m = min(n, len(x)); y[:m] = x[:m]; return y


def flatten(x, win=0.35):
    """take the slow level changes out of a recording (a pass fading in and out) so it can loop"""
    k = int(win * SR); e = np.sqrt(np.convolve(x ** 2, np.ones(k) / k, 'same')) + 1e-6
    return x / e * np.median(e)


def xloop(x, n, xf):
    """a seamless loop of n samples from x (at least n + xf samples): the xf samples after the end are cross-faded (equal power)
    into the start"""
    y = x[:n].copy(); u = np.linspace(0, 1, xf)
    y[:xf] = x[:xf] * np.sin(0.5 * np.pi * u) + x[n:n + xf] * np.cos(0.5 * np.pi * u)
    return y


# ---------------------------------------------------------------- periodic (loop) helpers: everything circular, so a loop stays a loop
def _F(n):
    return np.fft.rfftfreq(n, 1.0 / SR)


def circ_lp(x, f, order=2):
    """zero-phase low-pass in the frequency domain (periodic)"""
    F = _F(len(x)); return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (F / f) ** (2 * order)), len(x))


def circ_hp(x, f, order=2):
    F = np.maximum(_F(len(x)), 1e-3); return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (f / F) ** (2 * order)), len(x))


def circ_bp(x, lo, hi, order=2):
    return circ_hp(circ_lp(x, hi, order), lo, order)


def circ_peak(x, fc, q, gain_db):
    """a resonant bump (hull / cabin modes) in the frequency domain"""
    F = _F(len(x)); g = 10 ** (gain_db / 20.0)
    w = 1.0 + (g - 1.0) / (1.0 + ((F - fc) / (fc / q)) ** 2)
    return np.fft.irfft(np.fft.rfft(x) * w, len(x))


def circ_env(x, lo, hi, smooth=40.0):
    """amplitude envelope of the lo..hi band of a periodic signal (analytic signal, circular), smoothed below `smooth` Hz,
    scaled to 0..1"""
    b = circ_bp(x, lo, hi)
    e = np.abs(signal.hilbert(b))                         # hilbert is FFT based: circular already
    e = circ_lp(e, smooth, 2)
    e = e - e.min(); return e / (e.max() + 1e-12)


def circ_fit(x, n):
    """resample a periodic signal to exactly n samples (FFT resample keeps it periodic)"""
    return x if len(x) == n else signal.resample(x, n)


def circ_align(ref, x, lo=60.0, hi=500.0):
    """circularly shift x so its band envelope lines up with ref's (two loops of the same rotor recorded separately)"""
    a = circ_env(ref, lo, hi); b = circ_env(x, lo, hi)
    a = a - a.mean(); b = b - b.mean()
    c = np.fft.irfft(np.fft.rfft(a) * np.conj(np.fft.rfft(b)), len(a))
    k = int(np.argmax(c)); return np.roll(x, k), k


def beat_hz(x, lo=4.0, hi=30.0, band=(80.0, 2000.0)):
    """the strongest amplitude-modulation rate (blade pass) of a sound: envelope spectrum peak between lo and hi Hz"""
    b = signal.sosfilt(signal.butter(2, band, 'bandpass', fs=SR, output='sos'), x)
    e = np.abs(signal.hilbert(b)); e = e - e.mean()
    m = 8 * len(e); E = np.abs(np.fft.rfft(e * np.hanning(len(e)), m)); F = np.fft.rfftfreq(m, 1.0 / SR)
    sel = (F > lo) & (F < hi); k = np.argmax(E[sel])
    prom = float(E[sel][k] / (np.median(E[sel]) + 1e-12))
    return float(F[sel][k]), prom


def whole(f, n):
    """the nearest frequency with a whole number of cycles in n samples (so a tone loops)"""
    L = n / SR; return max(1, round(f * L)) / L
