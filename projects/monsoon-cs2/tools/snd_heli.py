"""snd_heli.py: overhaul 2 helicopter and gun audio for mg_monsoon (called by sounds.py; S = the sounds module for its dsp helpers).

Playtest 2: "helicopter sounds are lacklustre (doesn't feel like piloting anything); helicopter gun sounds are poor". Every recipe
here layers real recordings from the stock CS:GO VPK (snd_stock.py) under synthesised parts that give each sound its identity, and
falls back to a synthesised-only version without the VPK. Design notes, layer by layer: docs/SOUNDS.md.

Returns (name, array, loop, expectations) rows; sounds.py registers, writes and checks them, and writes the events.
"""
import numpy as np
import snd_stock as K
from snd_stock import SR, stock, onset, pk, pitch, fit, flatten, xloop, circ_lp, circ_hp, circ_bp, circ_peak, circ_env, circ_fit, circ_align, whole

UH_BEAT = 10.9          # UH-1 / AH-1 two-blade slap: 324 rpm x 2 blades (the Danger Zone loop measures 10.8-11.1 Hz)
GUN_INTERVAL = {'m230': 0.10, 'a127': 0.11, 'm60': 0.10, 'pk': 0.09}     # CONFIG.HELI_MODELS *.GUN.interval (s between rounds)
ROUNDS_PER_EVENT = 2    # = CONFIG.HELI.SOUND_EVERY: one gun event is two rounds


def _u(x):
    return x / (np.std(x) + 1e-12)


def _t(n):
    return np.arange(n) / SR


def tones(n, parts, phase=0.0):
    """sum of sines with whole cycles in n samples: parts = [(Hz, amplitude)]"""
    t = _t(n); return sum(a * np.sin(2 * np.pi * whole(f, n) * t + phase + 1.3 * i) for i, (f, a) in enumerate(parts))


# ================================================================ rotor loops (exterior)
def uh_rotor(S, rng):
    """UH / Apache exterior loop (4.14 s): the Danger Zone helicopter loop and its sweetener (aligned on their blade envelope) for
    the body and sub, then, locked to that same envelope, a synthesised blade CRACK (the slap that carries across a valley and that
    the bare loop lacks: it is 78 % below 120 Hz), a tip tick, blade-wash hiss, the tail rotor buzz and a thin turbine whine."""
    a = stock('vehicles/loud_helicopter_lp_01.wav'); b = stock('vehicles/loud_helicopter_sweeten_lp_01.wav')
    if a is None or b is None: return S.make_rotor(rng), False
    n = len(a); b = circ_fit(b, n); b, _ = circ_align(a, b)
    base = _u(a) * 0.75 + _u(b) * 1.0
    e = circ_env(base, 60.0, 500.0, 45.0)                        # 0..1 per blade pass, periodic
    t = _t(n)
    crack = _u(S.shaped_noise(n, rng, S.band(280, 2400)) * e ** 2.4)
    tick = _u(S.shaped_noise(n, rng, S.band(2200, 6500)) * e ** 5)
    wash = _u(S.shaped_noise(n, rng, S.band(500, 3500)) * (0.6 + 0.4 * e))
    tail = tones(n, [(57.0 * k, 1.0 / k ** 1.1) for k in range(1, 9)]) * (0.7 + 0.3 * np.cos(2 * np.pi * whole(5.45, n) * t))
    whine = tones(n, [(2950.0, 0.6), (4425.0, 0.25), (5900.0, 0.12)])
    x = _u(base) + crack * 0.42 + tick * 0.05 + wash * 0.09 + _u(tail) * 0.07 + _u(whine) * 0.022
    x = circ_hp(circ_peak(x, 170.0, 1.4, 3.0), 22.0)              # chest; nothing below hearing (the 11 Hz pass is felt as its harmonics)
    return S.clip(x / np.max(np.abs(x)), 1.3), True


def mi8_rotor(S, rng):
    """Mi-8 exterior loop (about 4 s, a whole number of blade passes): the receding half of a stock helicopter pass (a heavier,
    faster beat, 13.8 Hz, the Doppler already settled), its level flattened and cross-faded over 0.12 s at the same blade phase;
    under it a beat-locked sub thump and more low body (the five-blade weight), a lower blade crack, the TV2-117 whine and howl."""
    src = stock('ambient/playonce/machines/heli_pass_quick1.wav', 3.0, 5.6)
    if src is None: return S.make_rotor(rng), False
    y = flatten(S.hp(src, 25.0), 0.3)
    f, _ = K.beat_hz(y, 8.0, 20.0)
    nb = int(round(f * 4.0)); n = int(round(nb / f * SR)); xf = int(0.12 * SR)
    y = xloop(y, n, xf)
    e = circ_env(y, 60.0, 600.0, 50.0)
    t = _t(n)
    thump = _u(circ_lp(e ** 3 - np.mean(e ** 3), 110.0, 3))
    body = _u(circ_lp(y, 160.0, 2))
    # the recording's own beat is soft (envelope peak about 5 x its median, the UH loop's is 16 x): the crack rides a pulse train at
    # exactly nb passes per loop, phased on the envelope's own blade-pass component, so it lands on the recorded slaps
    th = np.angle(np.fft.rfft(e)[nb]); fr = (nb * t / (n / SR) + th / (2 * np.pi)) % 1.0
    pulse = np.exp(-fr / 0.10) * np.minimum(fr / 0.008, 1.0)
    crack = _u(S.shaped_noise(n, rng, S.band(200, 1600)) * pulse ** 1.5)
    whine = tones(n, [(3700.0, 0.6), (5550.0, 0.22), (1240.0, 0.3)]) * (0.85 + 0.15 * e)
    tail = tones(n, [(68.0 * k, 1.0 / k ** 1.2) for k in range(1, 7)]) * (0.75 + 0.25 * np.cos(2 * np.pi * whole(6.8, n) * t))
    y = 0.6 * _u(y) + 0.4 * _u(circ_lp(y, 900.0, 1))                 # darker than the pass as recorded: a bigger, nearer machine
    x = _u(y) + body * 0.7 + thump * 0.75 + crack * 0.55 + _u(whine) * 0.03 + _u(tail) * 0.05
    x = circ_hp(x, 22.0)                                             # the 13.8 Hz fundamental itself is inaudible headroom
    return S.clip(x / np.max(np.abs(x)), 1.3), True


def cockpit(S, rng, ext, gear, hum):
    """interior loop from its exterior loop (same length, same blade phase): the hull takes the top off (4th-order 420 Hz) and
    booms at 95 Hz, the blade pass is felt as a low vibration, the main gearbox sings (gear tones), the airframe rattles on each
    pass, cockpit airflow, the 400 Hz electrics"""
    n = len(ext); e = circ_env(ext, 60.0, 600.0, 40.0)
    muff = circ_peak(circ_lp(ext, 420.0, 4), 95.0, 1.2, 5.0)
    vib = _u(circ_bp(e ** 2 - np.mean(e ** 2), 25.0, 70.0, 2))       # the pass felt through the seat: its 2nd-6th harmonics
    gearbox = _u(tones(n, [(gear, 1.0), (gear * 2.0, 0.45), (gear * 3.02, 0.2), (gear * 0.5, 0.3)])) * (0.85 + 0.15 * e)
    rattle = _u(S.shaped_noise(n, rng, S.band(1800, 5200)) * e ** 6)
    air = _u(S.shaped_noise(n, rng, S.band(300, 2600)))
    elec = _u(tones(n, [(hum, 1.0), (hum * 2, 0.4), (hum * 3, 0.2)]))
    x = circ_hp(_u(muff) + vib * 0.5 + gearbox * 0.06 + rattle * 0.05 + air * 0.09 + elec * 0.012, 22.0)
    return S.clip(x / np.max(np.abs(x)), 1.2)


# ================================================================ turbine: start, spool up, shut down
def _rotor_pulses(S, rng, n, rate):
    """blade swishes at a time-varying rate (Hz array): noise bursts on each pass + their low thump"""
    ph = np.cumsum(rate) / SR; fr = ph % 1.0
    p = np.exp(-fr / 0.14) * np.minimum(fr / 0.01, 1.0)
    return S.bn(rng, n, 150, 1300) * p ** 1.5 + _u(S.lp(p - p.mean(), 120.0)) * 0.6


def turbine_start(S, rng):
    """4.5 s cold start: the starter motor winding up, igniter ticks, light-off, N1 whine climbing to governed speed, exhaust roar,
    the rotor starting to turn and accelerating to its blade pass; the last 1.2 s fades so the rotor loop (started about 3.0 s in,
    the script's SPOOL) takes over"""
    n = int(4.5 * SR); t = _t(n)
    fs = 900.0 - 720.0 * np.exp(-t / 0.7)
    starter = sum(np.sin(2 * np.pi * k * np.cumsum(fs) / SR) / k for k in range(1, 7))
    starter = S.bp(starter, 150, 4000) * np.minimum(t / 0.05, 1) * (1 - np.clip((t - 2.4) / 1.0, 0, 1))
    tick = np.zeros(n)
    for k in range(12):
        m = int(0.004 * SR); S.place(tick, S.hn(rng, m, 2500) * S.env(m, 0.0002, 0.0012), 0.35 + k / 7.0)
    lo = S.bn(rng, n, 60, 600) * S.env(n, 0.02, 0.35) ; lightoff = np.zeros(n); S.place(lightoff, lo[:int(1.5 * SR)], 1.1)
    tt = np.maximum(t - 1.1, 0); fn = 3150.0 - 2300.0 * np.exp(-tt / 1.2)
    ph = np.cumsum(fn) / SR
    n1 = (np.sin(2 * np.pi * ph) + 0.45 * np.sin(2 * np.pi * 1.5 * ph) + 0.3 * np.sin(2 * np.pi * 2 * ph)) * np.clip((t - 0.8) / 1.6, 0, 1)
    roar = S.bn(rng, n, 90, 700) * np.clip((t - 1.1) / 2.0, 0, 1) ** 1.5
    rate = UH_BEAT * (1 - np.exp(-np.maximum(t - 0.9, 0) / 1.6))
    rotor = _rotor_pulses(S, rng, n, rate) * np.clip((t - 0.9) / 3.0, 0, 1) ** 1.5
    x = _u(starter) * 0.35 + tick * 0.5 + _u(lightoff) * 0.8 + _u(n1) * 0.3 + _u(roar) * 0.4 + _u(rotor) * 0.7
    return S.fade_out(S.clip(x / np.max(np.abs(x)), 1.2), 1.2)


def turbine_spool(S, rng):
    """3.0 s spool UP from ground idle to flight (= CONFIG.HELI.SPOOL): whine climbing to governed speed, exhaust swelling under
    load, the blade pass tightening 9.6 -> 10.9 Hz and the slap biting harder; plays over the rotor loop"""
    n = int(3.0 * SR); t = _t(n)
    fw = 3150.0 - 550.0 * np.exp(-t / 0.8); ph = np.cumsum(fw) / SR
    whine = np.sin(2 * np.pi * ph) + 0.4 * np.sin(2 * np.pi * 1.5 * ph) + 0.25 * np.sin(2 * np.pi * 2 * ph)
    roar = S.bn(rng, n, 80, 900) * (0.4 + 0.6 * np.clip(t / 1.5, 0, 1))
    rate = 9.6 + 1.3 * (1 - np.exp(-t / 0.8))
    rotor = _rotor_pulses(S, rng, n, rate) * (0.5 + 0.5 * np.clip(t / 1.2, 0, 1))
    x = _u(whine) * 0.35 + _u(roar) * 0.5 + _u(rotor) * 0.7
    return S.fade_out(S.fade_in(S.clip(x / np.max(np.abs(x)), 1.2), 0.15), 0.8)


def turbine_stop(S, rng):
    """7 s shutdown / engine out: whine falling away (time constant 1.6 s), roar dying, the blades slowing from 10.9 Hz and swishing
    to a stop, a last gearbox whirr"""
    n = int(7.0 * SR); t = _t(n)
    fw = 380.0 + 2770.0 * np.exp(-t / 1.6); ph = np.cumsum(fw) / SR
    whine = (np.sin(2 * np.pi * ph) + 0.4 * np.sin(2 * np.pi * 1.5 * ph)) * np.exp(-t / 2.6)
    roar = S.bn(rng, n, 80, 800) * np.exp(-t / 0.9)
    rate = UH_BEAT * np.exp(-t / 2.8)
    rotor = _rotor_pulses(S, rng, n, rate) * np.exp(-t / 3.0)
    gear = np.sin(2 * np.pi * np.cumsum(900.0 * np.exp(-t / 2.2) + 40) / SR) * np.exp(-t / 2.0)
    x = _u(whine) * 0.4 + _u(roar) * 0.45 + _u(rotor) * 0.8 + _u(gear) * 0.05
    return S.fade_out(S.clip(x / np.max(np.abs(x)), 1.15), 1.5)


# ================================================================ cockpit tones (loops, through a small speaker)
def _speaker(x):
    return circ_bp(x, 350.0, 3800.0, 2)


def warn_lowrpm(S, rng):
    """1.0 s loop: the low-rotor-RPM horn, a raw two-tone horn (560 + 840 Hz) pulsing twice a second"""
    n = SR; t = _t(n)
    gate = 0.5 + 0.5 * np.tanh(np.cos(2 * np.pi * whole(2.0, n) * t) * 6)
    h = sum(a * np.sign(np.sin(2 * np.pi * whole(f, n) * t)) for f, a in ((560.0, 1.0), (840.0, 0.6)))
    return _speaker(h * gate)


def warn_overtq(S, rng):
    """0.5 s loop: overtorque, a fast high double beep (1320 Hz, 4 per second)"""
    n = SR // 2; t = _t(n)
    gate = (0.5 + 0.5 * np.tanh(np.sin(2 * np.pi * whole(4.0, n) * t) * 10))
    b = np.sin(2 * np.pi * whole(1320.0, n) * t) + 0.3 * np.sin(2 * np.pi * whole(2640.0, n) * t)
    return _speaker(b * gate)


def missile_lock(S, rng):
    """1.0 s loop: LOCK, a steady high tone (1760 Hz) with a slight 25 Hz buzz: unmistakable from the seek growl"""
    n = SR; t = _t(n)
    x = (np.sin(2 * np.pi * whole(1760.0, n) * t) + 0.25 * np.sin(2 * np.pi * whole(3520.0, n) * t)) * (0.85 + 0.15 * np.sin(2 * np.pi * whole(25.0, n) * t))
    return _speaker(x)


def missile_seek(S, rng):
    """1.0 s loop: SEEK, the seeker growl (a 620 Hz buzz, rough 22 Hz chop, slow wander)"""
    n = SR; t = _t(n)
    f = whole(620.0, n); w = 8.0 * np.sin(2 * np.pi * whole(3.0, n) * t)        # the wander integrates to 0 over whole cycles: it loops
    ph = 2 * np.pi * f * t + 2 * np.pi * np.cumsum(w) / SR
    car = np.sign(np.sin(ph)) * 0.6 + np.sin(ph)
    chop = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * whole(22.0, n) * t))
    return _speaker(car * chop)


# ================================================================ guns
# rec: [(stock path, varispeed, gain)]; sub: (f0, f1, tau, decay, gain) the chest thump; mech: [(Hz, decay s)] the action / chain
# (24 Dec, second live test: the PAVN gun "blunted and sounds muted") low = a high-pass (Hz), edge = that much of what lies above 2.2 kHz added again:
# for the three helicopter guns, which put 55 to 85 % of a round's energy under 150 Hz
GUNS = {
    'm230': dict(rec=[('weapons/50cal_shoot.wav', 0.76, 1.0), ('weapons/awp/awp_01.wav', 0.72, 0.6)], sub=(130, 45, 0.03, 0.06, 0.35),
                 crack=0.9, mech=((1120, 0.03), (2730, 0.02), (4310, 0.012)), mechg=0.12, tau=0.26, cut=12000, ring=0.12, low=70, edge=0.35, drive=2.2),
    'a127': dict(rec=[('weapons/50cal_shoot.wav', 0.93, 1.0), ('weapons/ak47/ak47_01.wav', 0.85, 0.5)], sub=(160, 52, 0.03, 0.06, 0.3),
                 crack=0.9, mech=((930, 0.05), (1740, 0.03), (2890, 0.02)), mechg=0.10, tau=0.24, cut=12000, low=80, edge=0.3, drive=2.2),
    'm60':  dict(rec=[('weapons/m249/m249-1.wav', 0.86, 1.0), ('weapons/ak47/ak47_01.wav', 0.92, 0.45)], sub=(190, 70, 0.02, 0.05, 0.4),
                 crack=1.0, mech=((1460, 0.03), (2380, 0.02), (3710, 0.014)), mechg=0.08, tau=0.22, cut=11000),
    'pk':   dict(rec=[('weapons/negev/negev-1.wav', 0.95, 1.0), ('weapons/ak47/ak47_01.wav', 1.0, 0.7)], sub=(200, 72, 0.02, 0.04, 0.15),
                 crack=1.0, mech=((1580, 0.03), (2520, 0.02), (3900, 0.014)), mechg=0.10, tau=0.18, cut=11000, low=100, edge=0.15, drive=2.2),
    'mount': dict(rec=[('weapons/50cal_shoot.wav', 0.97, 1.0), ('weapons/m249/m249-1.wav', 0.82, 0.3)], sub=(165, 50, 0.03, 0.09, 0.75),
                  crack=0.9, mech=((880, 0.05), (1690, 0.03), (2810, 0.02)), mechg=0.07, tau=0.28, cut=9000),
}


HOLD, BODY = 0.035, 0.045      # each recorded report: full for HOLD s, then 82 % of it dies with BODY s and 18 % rings on with the gun's tau


def _rec(path, ratio, m, tau, ring=0.18):
    """a recorded report from its main blast (onset at half the peak: the .50 cal has a breech click 25 ms ahead), varispeed, then
    gated: the stock reports are 250 ms of dense blast, longer than a round (90-110 ms), so a burst of them is one smear. Gated
    to a 35 ms punch with a fast fall and a quiet ring, every round of a burst stands out (-9 dB between rounds at 0.1 s)."""
    s = stock(path)
    if s is None: return None
    s = s[max(0, onset(s, 0.5) - int(0.0015 * SR)):]
    s = fit(pitch(s, ratio), m) * pk(s)
    t = _t(m); u = np.maximum(t - HOLD, 0)
    return s * np.where(t < HOLD, 1.0, (1 - ring) * np.exp(-u / BODY) + ring * np.exp(-u / tau))


def gun_shot(S, rng, kind, v):
    """one round: recorded reports (varispeed per gun and variant) + a synthesised crack, chest thump and action; None without the VPK"""
    g = GUNS[kind]; m = int(0.6 * SR); r = 1.0 + 0.025 * (v - 1)
    body = np.zeros(m)
    for k, (path, ratio, gain) in enumerate(g['rec']):
        s = _rec(path, ratio * r, m, g['tau'], g.get('ring', 0.18) if k == 0 else 0.0)        # second layers: punch only (their own late bumps
                                                                               # read as an extra round)
        if s is None: return None
        body += s * gain
    crack = S.hn(rng, m, 1500) * S.env(m, 0.0003, 0.006)
    f0, f1, tau, dec, sg = g['sub']; sub = S.sweep(m, f0 * r, f1, tau) * S.env(m, 0.001, dec)
    t = _t(m)
    mech = sum(np.sin(2 * np.pi * f * r * t + i) * S.env(m, 0.001, d) for i, (f, d) in enumerate(g['mech']))
    x = body / (np.max(np.abs(body)) + 1e-9) + crack * g['crack'] * 0.35 + sub * sg * 0.8 + mech * g['mechg']
    x = S.lp(x, g['cut'], 2) if g['cut'] < 10000 else x
    if 'low' in g: x = S.hp(x, g['low'], 1); x = x + g['edge'] * S.hp(x, 2200, 2)
    return S.clip(x / np.max(np.abs(x)), g.get('drive', 1.4))


def gun_event(S, rng, kind, v, rounds):
    """`rounds` rounds at the gun's interval (2 = one event per CONFIG.HELI.SOUND_EVERY), then the valley: short outdoor reverb and
    a slap echo off the karst. Each round a slightly different variant, so a burst never machine-guns the same sample."""
    iv = GUN_INTERVAL.get(kind, 0.1)
    shots = [gun_shot(S, rng, kind, (v + k) % 3) for k in range(rounds)]
    if shots[0] is None: return None
    buf = np.zeros(int((0.006 + iv * (rounds - 1) + 0.6) * SR))
    for k, s in enumerate(shots): S.place(buf, s * (1.0 if k == 0 else 0.93), 0.004 + k * iv * (1 + 0.02 * (rng.rand() - 0.5)))
    big = kind in ('m230', 'a127', 'mount')
    x = S.reverb(buf, 0.9 if big else 0.7, rng, 0.25 if big else 0.2, 0.25, 90, 2400, pre=0.04, echoes=((0.32 + 0.03 * v, 0.08, 800),))
    return S.fade_out(x, 0.35)


def gun_tail(S, rng, heavy):
    """2.6 s: the end of a burst rolling round the valley (the recorded report's own tail from 0.12 s, low-passed, a long outdoor
    reverb and two karst echoes); the script plays it when the trigger is let go"""
    path, ratio = ('weapons/50cal_shoot.wav', 0.8) if heavy else ('weapons/m249/m249-1.wav', 0.9)
    s = stock(path)
    n = int(1.4 * SR)
    if s is None: src = S.bn(rng, n, 60, 900) * S.env(n, 0.01, 0.3)
    else:
        s = pitch(s[onset(s):], ratio); src = fit(s[int(0.12 * SR):], n) * pk(s) * S.env(n, 0.03, 0.45)
    src = S.lp(src, 1800 if heavy else 2600, 2)
    x = S.reverb(src, 1.6, rng, 0.6, 0.55, 50, 1500, pre=0.05, echoes=((0.45, 0.22, 600), (1.05, 0.12, 380)))
    return S.fade_out(S.fade_in(x, 0.03), 1.0)


# ================================================================ rockets and missiles
def heli_rocket(S, rng, v):
    """Hydra / S-5 leaving the pod: the synthesised igniter bang and rasping whoosh (sounds.make_rocket_launch) with a recorded
    missile pass (from its loudest point on, falling away) for the tearing motor"""
    syn = S.make_rocket_launch(rng, v)
    src = stock('survival/missile_close_02.wav')
    if src is None: return syn
    i = int(np.argmax(np.convolve(src ** 2, np.ones(2048), 'same')))
    w = fit(pitch(src[max(0, i - int(0.05 * SR)):], 1.12 - 0.06 * v), len(syn)) * pk(src)
    w = S.fade_in(w * np.exp(-_t(len(w)) / 0.45), 0.01)
    x = syn / np.max(np.abs(syn)) * 0.85 + w * 0.7
    return S.fade_out(S.clip(x / np.max(np.abs(x)), 1.2), 0.25)


def heli_missile(S, rng, v):
    """3.2 s guided missile off the rail: ejection thunk, ignition bang 0.12 s later, then a hard motor roar pulling away (a
    recorded missile pass from its peak on, plus a synthesised whoosh falling from 3.8 kHz) with motor crackle"""
    n = int(3.2 * SR); t = _t(n)
    thunk = S.sweep(n, 160, 60, 0.03) * S.env(n, 0.001, 0.05) + S.bn(rng, n, 200, 2000) * S.env(n, 0.0005, 0.012) * 0.5
    ign = np.zeros(n); S.place(ign, S.bn(rng, n, 300, 4000)[:int(0.4 * SR)] * S.env(int(0.4 * SR), 0.0005, 0.015), 0.12)
    roar = np.zeros(n); r = S.whoosh(n - int(0.12 * SR), rng, 3800 - 200 * v, 700, tau=0.9) * np.exp(-_t(n - int(0.12 * SR)) / 1.1)
    S.place(roar, r, 0.12)
    crackle = S.hn(rng, n, 2500) * (S.ln(rng, n, 60) > 1.2) * np.exp(-np.maximum(t - 0.12, 0) / 0.9) * (t > 0.12)
    x = thunk * 0.9 + ign * 1.0 + roar * 0.8 + crackle * 0.25
    src = stock('survival/missile_close_01.wav')
    if src is not None:
        i = int(np.argmax(np.convolve(src ** 2, np.ones(2048), 'same')))
        w = fit(src[i:], n - int(0.12 * SR)) * pk(src) * np.exp(-_t(n - int(0.12 * SR)) / 1.0)
        rec = np.zeros(n); S.place(rec, S.fade_in(w, 0.02), 0.12); x = x / np.max(np.abs(x)) + rec * 0.8
    return S.fade_out(S.clip(x / np.max(np.abs(x)), 1.25), 0.8)


def missile_motor(S, rng):
    """1.5 s loop for a flying missile (start it on the missile prop): motor roar with a 41 Hz flutter, crackle, hiss"""
    n = int(1.5 * SR); t = _t(n)
    roar = _u(S.shaped_noise(n, rng, S.band(150, 3500))) * (1 + 0.25 * np.sin(2 * np.pi * whole(41.0, n) * t))
    spikes = S.shaped_noise(n, rng, S.band(20, 120)); spikes = np.maximum(spikes - 1.3, 0)
    crackle = _u(S.shaped_noise(n, rng, S.band(2000, 8000))) * spikes
    hiss = _u(S.shaped_noise(n, rng, S.band(4000, 12000)))
    x = roar + crackle * 0.6 + hiss * 0.15
    return S.clip(x / np.max(np.abs(x)), 1.3)


# ================================================================ build list
def build(S):
    """the overhaul 2 sounds: [(name, array, loop, expect)] and whether the stock VPK was used"""
    R = np.random.RandomState
    out = []; rec = K.available()
    uh, ok1 = uh_rotor(S, R(201)); mi, ok2 = mi8_rotor(S, R(202))
    out.append(('heli_uh_rotor', uh, True, dict(low=(0.5, 20, 500), centroid=(90, 900), beat=(9.5, 12.5) if ok1 else (4, 30))))
    out.append(('heli_mi8_rotor', mi, True, dict(low=(0.5, 20, 500), centroid=(90, 1100), beat=(12.0, 16.5) if ok2 else (4, 30))))
    out.append(('heli_cockpit_us', cockpit(S, R(203), uh, 1180.0, 400.0), True, dict(low=(0.8, 20, 500), centroid=(40, 500))))
    out.append(('heli_cockpit_ru', cockpit(S, R(204), mi, 880.0, 400.0), True, dict(low=(0.8, 20, 500), centroid=(40, 500))))
    out.append(('heli_turbine_start', turbine_start(S, R(205)), False, dict(dur=(4.4, 4.6), centroid=(150, 3000))))
    out.append(('heli_turbine_spool', turbine_spool(S, R(206)), False, dict(dur=(2.9, 3.1), centroid=(150, 3000))))
    out.append(('heli_turbine_stop', turbine_stop(S, R(207)), False, dict(dur=(6.9, 7.1), centroid=(100, 3000))))
    out.append(('heli_warn_lowrpm', warn_lowrpm(S, R(208)), True, dict(centroid=(500, 2500), mid=(0.5, 400, 3000))))
    out.append(('heli_warn_overtq', warn_overtq(S, R(209)), True, dict(centroid=(1000, 3000), mid=(0.5, 1000, 3000))))
    out.append(('heli_missile_lock', missile_lock(S, R(210)), True, dict(centroid=(1500, 2600))))
    out.append(('heli_missile_seek', missile_seek(S, R(211)), True, dict(centroid=(500, 2000))))
    out.append(('heli_missile_motor', missile_motor(S, R(212)), True, dict(centroid=(500, 4000))))
    for v in range(2):
        out.append(('heli_rocket_%d' % (v + 1), heli_rocket(S, R(213 + v), v), False, dict(centroid=(400, 3500), dur=(1.3, 2.3))))
        out.append(('heli_missile_%d' % (v + 1), heli_missile(S, R(215 + v), v), False, dict(centroid=(400, 3500), dur=(3.1, 3.3))))
    if rec:
        for kind, seed in (('m230', 220), ('a127', 230), ('m60', 240), ('pk', 250)):
            iv = GUN_INTERVAL[kind]
            for v in range(3):
                x = gun_event(S, R(seed + v), kind, v, ROUNDS_PER_EVENT)
                out.append(('gun_%s_%d' % (kind, v + 1), x, False, dict(centroid=(80, 2500), rounds=(ROUNDS_PER_EVENT, iv), dur=(1.0, 1.8))))
        for v in range(4):
            out.append(('mount_gun_%d' % (v + 1), gun_event(S, R(260 + v), 'mount', v % 3, 1), False, dict(centroid=(80, 2500), rounds=(1, 0.1), dur=(0.9, 1.8))))
        out.append(('gun_tail_heavy', gun_tail(S, R(270), True), False, dict(low=(0.5, 20, 500), dur=(2.5, 3.2))))
        out.append(('gun_tail_light', gun_tail(S, R(271), False), False, dict(low=(0.3, 20, 500), dur=(2.5, 3.2))))
    else:                                                            # no VPK: the overhaul 1 synthesised shots, as doublets
        for kind, seed in (('m230', 220), ('a127', 230), ('m60', 240), ('pk', 250)):
            iv = GUN_INTERVAL[kind]
            for v in range(3):
                s = S.make_heli_gun(R(seed + v), v); buf = np.zeros(len(s) + int(iv * SR) + 64)
                S.place(buf, s, 0.002); S.place(buf, s * 0.93, 0.002 + iv)
                out.append(('gun_%s_%d' % (kind, v + 1), buf, False, dict(rounds=(2, iv))))
        out.append(('gun_tail_heavy', gun_tail(S, R(270), True), False, {}))
        out.append(('gun_tail_light', gun_tail(S, R(271), False), False, {}))
    return out, rec


def files(stem, n=None):
    return ['sounds/mv/%s.vsnd' % stem] if n is None else ['sounds/mv/%s_%d.vsnd' % (stem, i + 1) for i in range(n)]


ROTOR = [(0, 1), (700, 1), (2500, 0.55), (5000, 0.25), (7500, 0.08), (9000, 0)]     # audible across the valley, gone at 9000 u
CABIN = [(0, 1), (220, 1), (500, 0.25), (800, 0)]                                   # the crew (and someone right beside the hull)
CREW = [(0, 1), (200, 1), (450, 0.2), (700, 0)]


def ev_gun(S, name, fl, reach):
    """a helicopter gun's report. csgo_mega's own defaults (soundstacks_csgo_mega.vsndstck) are mixgroup "Dialog", which CS2's mixer table does not
    even have, and never the plain recording near the ear: every report went through the 3D and distance filters, 100 u off as at 3000. So, as CS2's
    own guns: the Weapons group (0.6 in Default_Mix, hence the volume), and the recording as it is within 260 u (the crew), all 3D from 600 u on.
    No occlusion: the pivot lies inside the hull's own collision"""
    near = ['mixgroup = "Weapons"', 'preload_vsnds = true', 'occlusion_intensity = 0.0', 'distance_effect_mix = 1.0', 'use_distance_volume_mapping_curve = true',
            'use_distance_unfiltered_stereo_mapping_curve = true', 'distance_unfiltered_stereo_mapping_curve ='] + S.E.curve([(0, 1), (260, 1), (600, 0)])
    return S.ev3d(name, fl, 1.6, S.far(reach), pitch=(0.97, 1.03), extra=near)


def events(S, have_mount):
    """the overhaul 2 events (contract names from the overhaul 2 brief; docs/SOUNDS.md), plus the overhaul 1 names re-pointed at the
    new files so the map's existing emitters (mv_heli_eng/gun/gun2/rkt_*, mv_mount_snd_*) get the new sounds without a rewire"""
    ev3d, far = S.ev3d, S.far
    ev = [
        ev3d('mv.heli_uh_rotor_loop', files('heli_uh_rotor'), 1.0, ROTOR),
        ev3d('mv.heli_mi8_rotor_loop', files('heli_mi8_rotor'), 1.0, ROTOR),
        ev3d('mv.heli_cockpit_loop_us', files('heli_cockpit_us'), 0.85, CABIN),
        ev3d('mv.heli_cockpit_loop_ru', files('heli_cockpit_ru'), 0.85, CABIN),
        ev3d('mv.heli_turbine_start', files('heli_turbine_start'), 0.9, far(6000, 0.1, 0.35, 0.45)),
        ev3d('mv.heli_turbine_spool', files('heli_turbine_spool'), 0.8, far(6000, 0.1, 0.35, 0.45)),
        ev3d('mv.heli_turbine_stop', files('heli_turbine_stop'), 0.9, far(6000, 0.1, 0.35, 0.45)),
        ev3d('mv.heli_warn_lowrpm', files('heli_warn_lowrpm'), 0.55, CREW),
        ev3d('mv.heli_warn_overtq', files('heli_warn_overtq'), 0.5, CREW),
        ev_gun(S, 'mv.heli_gun_m230', files('gun_m230', 3), 8000),
        ev_gun(S, 'mv.heli_gun_a127', files('gun_a127', 3), 8000),
        ev_gun(S, 'mv.heli_gun_m60_door', files('gun_m60', 3), 6500),
        ev_gun(S, 'mv.heli_gun_pk_door', files('gun_pk', 3), 6500),
        ev3d('mv.heli_gun_tail_heavy', files('gun_tail_heavy'), 0.8, far(9000, 0.1, 0.4, 0.5)),
        ev3d('mv.heli_gun_tail_light', files('gun_tail_light'), 0.7, far(7000, 0.1, 0.4, 0.5)),
        ev3d('mv.heli_rocket', files('heli_rocket', 2), 1.0, far(7000), pitch=(0.95, 1.05)),
        ev3d('mv.heli_missile', files('heli_missile', 2), 1.0, far(8000), pitch=(0.97, 1.03)),
        ev3d('mv.heli_missile_motor', files('heli_missile_motor'), 0.85, [(0, 1), (500, 1), (2000, 0.4), (5000, 0)]),
        ev3d('mv.heli_missile_lock', files('heli_missile_lock'), 0.5, CREW),
        ev3d('mv.heli_missile_seek', files('heli_missile_seek'), 0.45, CREW),
        # overhaul 1 names, kept for the emitters already in the map
        ev3d('mv.heli_rotor', files('heli_uh_rotor'), 1.0, ROTOR),
        ev3d('mv.heli_gun', files('gun_a127', 3), 1.0, far(8000), pitch=(0.97, 1.03)),
        ev3d('mv.rocket_launch', files('heli_rocket', 2), 1.0, far(7000), pitch=(0.95, 1.05)),
        ev3d('mv.mount_gun', files('mount_gun', 4) if have_mount else S.STOCK_M249, 1.0, far(7500), pitch=(0.96, 1.03)),
    ]
    return ev


CONTRACT = ['mv.heli_uh_rotor_loop', 'mv.heli_mi8_rotor_loop', 'mv.heli_cockpit_loop_us', 'mv.heli_cockpit_loop_ru', 'mv.heli_turbine_start',
            'mv.heli_turbine_spool', 'mv.heli_warn_lowrpm', 'mv.heli_warn_overtq', 'mv.heli_gun_m230', 'mv.heli_gun_a127',
            'mv.heli_gun_m60_door', 'mv.heli_gun_pk_door', 'mv.heli_rocket', 'mv.heli_missile', 'mv.heli_missile_lock']
