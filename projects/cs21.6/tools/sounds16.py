"""convert(src, dst): a 1.6 wav as 44.1 kHz 16-bit mono, as CS2 wants it. Used by tools/extras16.py (sounds.py has the same as part of its run)."""
import os, wave
import numpy as np


def convert(src, dst):
    with wave.open(src, 'rb') as w: ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes(); data = w.readframes(n)
    a = (np.frombuffer(data, np.uint8).astype(np.float32) - 128) * 256 if sw == 1 else np.frombuffer(data, np.int16).astype(np.float32)
    if ch == 2: a = a.reshape(-1, 2).mean(1)
    b = np.interp(np.arange(0, len(a), rate / 44100.0), np.arange(len(a)), a); os.makedirs(os.path.dirname(dst), exist_ok=True)
    with wave.open(dst, 'wb') as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(44100); o.writeframes(np.clip(b, -32768, 32767).astype(np.int16).tobytes())
