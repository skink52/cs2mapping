"""snd_check.py: a look at the overhaul 2 helicopter / gun sounds after sounds.py wrote them (no listening needed to catch the
obvious): one row per sound with its spectrogram (log frequency 30 Hz - 16 kHz, 60 dB range) and its RMS curve (10 ms, dB) drawn
over it, loops shown twice end to end so a seam would show as a break.

usage: snd_check.py [<addon content out>] [--all]     default ../out/addon; --all draws every mv sound, not only the overhaul 2 set
  writes ../out/sounds_board.png and prints per sound: length, RMS min / median / max over 10 ms windows, and for loops the RMS
  step across the seam against the loop's own window-to-window spread (a seam that would pump)
"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
SET = ('heli_uh_rotor', 'heli_mi8_rotor', 'heli_cockpit_us', 'heli_cockpit_ru', 'heli_turbine', 'heli_turbine_start', 'heli_turbine_spool',
       'heli_turbine_stop', 'heli_warn_lowrpm', 'heli_warn_overtq', 'heli_missile_lock', 'heli_missile_seek', 'heli_missile_motor',
       'heli_rocket_1', 'heli_missile_1', 'gun_m230_1', 'gun_a127_1', 'gun_m60_1', 'gun_pk_1', 'mount_gun_1', 'gun_tail_heavy', 'gun_tail_light')


def read_wav(p):
    raw = open(p, 'rb').read(); i = 12; ch = 1; loop = False
    while i < len(raw) - 8:
        cid = raw[i:i + 4]; sz = struct.unpack('<I', raw[i + 4:i + 8])[0]
        if cid == b'fmt ': ch = struct.unpack('<H', raw[i + 10:i + 12])[0]
        if cid == b'smpl': loop = True
        if cid == b'data':
            x = np.frombuffer(raw[i + 8:i + 8 + sz], '<i2').astype(float) / 32767.0
            return (x.reshape(-1, ch).mean(axis=1) if ch > 1 else x), loop
        i += 8 + sz + (sz & 1)
    raise ValueError(p)


def spectro(x, w, h):
    nfft = 2048; hop = max(64, (len(x) - nfft) // w)
    frames = [x[i:i + nfft] * np.hanning(nfft) for i in range(0, max(1, len(x) - nfft), hop)][:w]
    S = 20 * np.log10(np.abs(np.fft.rfft(np.array(frames), axis=1)) + 1e-9)
    f = np.fft.rfftfreq(nfft, 1.0 / SR)
    rows = np.geomspace(30, 16000, h)[::-1]
    idx = np.clip(np.searchsorted(f, rows), 0, len(f) - 1)
    img = S[:, idx].T
    img = np.clip((img - (img.max() - 60)) / 60.0, 0, 1)
    return img


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    d = os.path.join(args[0] if args else os.path.join(HERE, '..', 'out', 'addon'), 'sounds', 'mv')
    names = sorted(f[:-4] for f in os.listdir(d) if f.endswith('.wav')) if '--all' in argv else [s for s in SET if os.path.exists(os.path.join(d, s + '.wav'))]
    W, H, L = 900, 90, 170
    board = Image.new('RGB', (W + L, H * len(names)), (12, 12, 16)); dr = ImageDraw.Draw(board)
    print('%-20s %6s %8s %8s %8s  %s' % ('sound', 'sec', 'rms min', 'rms med', 'rms max', 'loop seam (RMS step dB vs its spread)'))
    for k, name in enumerate(names):
        x, loop = read_wav(os.path.join(d, name + '.wav'))
        y = np.tile(x, 2) if loop else x
        img = spectro(y, W, H)
        rgb = np.stack([img ** 0.8 * 255, img ** 1.6 * 210, (1 - img) * img * 300 + img ** 3 * 255], -1).clip(0, 255).astype(np.uint8)
        board.paste(Image.fromarray(rgb), (L, k * H))
        win = int(0.01 * SR); r = np.sqrt(np.convolve(y ** 2, np.ones(win) / win, 'valid')[::win]) + 1e-9
        db = 20 * np.log10(r); pts = [(L + i * W / len(db), k * H + H - 4 - (v + 60) / 60 * (H - 8)) for i, v in enumerate(np.clip(db, -60, 0))]
        dr.line(pts, fill=(255, 255, 255), width=1)
        if loop: dr.line([(L + W / 2, k * H), (L + W / 2, k * H + H)], fill=(80, 200, 255))
        dr.text((6, k * H + 6), name, fill=(230, 230, 230)); dr.text((6, k * H + 22), '%.2f s%s' % (len(x) / SR, '  loop' if loop else ''), fill=(150, 150, 160))
        rx = 20 * np.log10(np.sqrt(np.convolve(x ** 2, np.ones(win) / win, 'valid')[::win]) + 1e-9)
        seam = ''
        if loop:
            step = abs(rx[0] - rx[-1]); spread = np.percentile(np.abs(np.diff(rx)), 95)
            seam = '%.1f dB vs %.1f dB%s' % (step, spread, '  PUMPS' if step > spread * 1.5 + 1 else '')
        print('%-20s %6.2f %8.1f %8.1f %8.1f  %s' % (name, len(x) / SR, rx.min(), np.median(rx), rx.max(), seam))
    out = os.path.join(HERE, '..', 'out', 'sounds_board.png')
    board.save(out); print('board: %s (%d sounds)' % (os.path.normpath(out), len(names)))


if __name__ == '__main__':
    main(sys.argv[1:])
