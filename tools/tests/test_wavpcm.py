"""stage_c.wav_to_pcm16 on MS and IMA ADPCM (CS2's compiler dies on ADPCM). Synthetic data only. AI-generated."""
import math, os, struct, sys, unittest
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import stage_c


def wav(fmt, data, extra=()):
    body = b''
    for cid, c in [(b'fmt ', fmt), (b'data', data)] + list(extra): body += cid + struct.pack('<I', len(c)) + c + (b'\0' if len(c) & 1 else b'')
    return b'RIFF' + struct.pack('<I', 4 + len(body)) + b'WAVE' + body


def chunks(b):
    i, out = 12, {}
    while i + 8 <= len(b):
        n = struct.unpack('<I', b[i + 4:i + 8])[0]; out[b[i:i + 4]] = b[i + 8:i + 8 + n]; i += 8 + n + (n & 1)
    return out


def ms_encode(x, align):
    """mono, predictor 0 only (256, 0), nearest nibble, high nibble first"""
    per, out = (align - 7) * 2 + 2, b''
    for at in range(0, len(x), per):
        b = (x[at:at + per] + [0] * per)[:per]
        d, s, nibs = 64, b[1], []
        out += struct.pack('<Bhhh', 0, d, b[1], b[0])
        for v in b[2:]:
            q = max(-8, min(7, round((v - s) / d))); s = max(-32768, min(32767, s + q * d)); nibs.append(q & 15)
            d = max(16, (stage_c._MS_ADAPT[q & 15] * d) >> 8)
        out += bytes(nibs[k] << 4 | nibs[k + 1] for k in range(0, len(nibs), 2))
    return out


def ima_encode(x, align):
    per, out, idx = (align - 4) * 2 + 1, b'', 0
    for at in range(0, len(x), per):
        b = (x[at:at + per] + [0] * per)[:per]
        s, nibs = b[0], []
        out += struct.pack('<hBB', s, idx, 0)
        for v in b[1:]:
            st = stage_c._IMA_STEP[idx]; e = v - s; n = 8 if e < 0 else 0; e = abs(e); d = st >> 3
            for bit, part in ((4, st), (2, st >> 1), (1, st >> 2)):
                if e >= part: n |= bit; e -= part; d += part
            s = max(-32768, min(32767, s - d if n & 8 else s + d)); idx = min(88, max(0, idx + stage_c._IMA_INDEX[n & 7])); nibs.append(n)
        out += bytes(nibs[k] | nibs[k + 1] << 4 for k in range(0, len(nibs), 2))
    return out


TONE = [int(9000 * math.sin(k * 2 * math.pi * 220 / 22050)) for k in range(4000)]


class Adpcm(unittest.TestCase):
    def check(self, fmt, data, name):
        src = wav(fmt, data, [(b'fact', struct.pack('<I', len(TONE))), (b'cue ', struct.pack('<I', 0))])
        new, note = stage_c.wav_to_pcm16(src)
        self.assertIn(name, note)
        c = chunks(new)
        self.assertEqual(struct.unpack('<HHIIHH', c[b'fmt ']), (1, 1, 22050, 44100, 2, 16))
        self.assertIn(b'cue ', c); self.assertNotIn(b'fact', c)
        y = struct.unpack('<%dh' % (len(c[b'data']) // 2), c[b'data'])
        self.assertEqual(len(y), len(TONE))
        self.assertLess(math.sqrt(sum((a - b) ** 2 for a, b in zip(TONE, y)) / len(y)), 600)
        self.assertEqual(stage_c.wav_to_pcm16(new), (None, None))

    def test_ms(self):
        co = b''.join(struct.pack('<hh', *p) for p in stage_c._MS_COEF)
        self.check(struct.pack('<HHIIHHHHH', 2, 1, 22050, 11155, 512, 4, 32, 1012, 7) + co, ms_encode(TONE, 512), 'MS ADPCM')

    def test_ima(self):
        self.check(struct.pack('<HHIIHHHH', 17, 1, 22050, 11100, 512, 4, 2, 1017), ima_encode(TONE, 512), 'IMA ADPCM')

    def test_stereo_order(self):
        blk = bytes([0, 0]) + struct.pack('<6h', 16, 16, 100, -100, 100, -100) + b'\0' * 8
        new, _ = stage_c.wav_to_pcm16(wav(struct.pack('<HHIIHH', 2, 2, 22050, 22311, len(blk), 4), blk))
        y = struct.unpack('<%dh' % (len(chunks(new)[b'data']) // 2), chunks(new)[b'data'])
        self.assertEqual(set(y[::2]), {100}); self.assertEqual(set(y[1::2]), {-100})

    def test_other_codec_is_reported(self):
        new, note = stage_c.wav_to_pcm16(wav(struct.pack('<HHIIHH', 85, 1, 22050, 4000, 1, 0), b'\0' * 64))
        self.assertIsNone(new); self.assertIn('85', note)


if __name__ == '__main__':
    unittest.main()
