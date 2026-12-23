"""British markings on the SPAD VII (skink52, 23 Dec 2026): red and blue of the four wing roundels change places (blue outside), the French stork gives way to
19 Squadron's black dumb-bell and the numeral to a fuselage roundel (both look the same from every side, so the mirrored islands do not matter), and the French
"S 245" goes from the rudder. The stripes stay: blue at the hinge on both sides' machines. Only the colour texture changes.
    python tools/spad_british.py <plane_spad7_skin_color.png> <out.png>          the input must be the French one (hash checked)
AI-generated (Claude) for skink52."""
import hashlib, sys
import cv2, numpy as np
FRENCH = None if '--any' in sys.argv else 'da9cad95f0a084c2845b7ce362ff23fcc684ce1ef7cdae245ec6fd7cd1dd70f8'
WING = ((923, 290), (3847, 243), (2367, 750), (796, 1269)); R = 151                       # centres and outer radius, px of the 4096 atlas
SIDES = (((760, 1829, 1192, 2063), (980, 1946), (1279, 1946)), ((2399, 1829, 2812, 2063), (2605, 1941), (2915, 1943)))      # box of both marks, dumb-bell, roundel

def disc(shape, c, r, soft=1.5):
    y, x = np.ogrid[:shape[0], :shape[1]]; return np.clip((r - np.hypot(x - c[0], y - c[1])) / soft + .5, 0, 1)[..., None]

def main(src, dst):
    raw = open(src, 'rb').read(); h = hashlib.sha256(raw).hexdigest()
    if FRENCH and h != FRENCH: sys.exit('not the French texture this was made for: ' + h[:16])
    a = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR).astype(np.float32); H = a.shape
    for c in WING:                                                                        # a channel swap keeps ribs, dirt and shading
        m = disc(H, c, R - .5); a = a * (1 - m) + a[..., ::-1] * m
    b = a.astype(np.uint8); B, G, Rr = [b[..., i].astype(int) for i in range(3)]; wipe = np.zeros(H[:2], np.uint8)
    for x0, y0, x1, y1 in ((760, 1860, 1370, 2030), (2390, 1860, 3010, 2030)):            # stork and numeral: red on doped linen
        z = np.s_[y0:y1, x0:x1]; wipe[z] = ((Rr[z] - G[z] > 55) & (Rr[z] - B[z] > 60)) * 255
    wipe = cv2.dilate(wipe, np.ones((9, 9), np.uint8)); b = cv2.inpaint(b, wipe, 7, cv2.INPAINT_TELEA)
    for x0, x1, xs in ((3480, 3592, 3440), (3716, 3818, 3860)):                            # "S 245": each row takes the clean stripe beside it
        for y in range(1850, 2042): b[y, x0:x1] = b[y, xs:xs + 24].mean(0)
    a = b.astype(np.float32); lum = a.mean(2, keepdims=True); base = cv2.GaussianBlur(lum, (0, 0), 25)[..., None]; shade = np.clip(lum / base, .6, 1.15)
    def paint(m, bgr):
        nonlocal a; m = m * .93; a = a * (1 - m) + np.array(bgr, np.float32) * shade * m
    for _, d, r in SIDES:
        bar = np.zeros(H[:2] + (1,), np.float32); bar[d[1] - 9:d[1] + 9, d[0] - 80:d[0] + 80] = 1
        paint(np.maximum(np.maximum(bar, disc(H, (d[0] - 80, d[1]), 36)), disc(H, (d[0] + 80, d[1]), 36)), (26, 26, 28))
        for rad, col in ((58, (196, 30, 28)), (39, (222, 226, 228)), (19, (26, 24, 196))): paint(disc(H, r, rad), col)
    cv2.imwrite(dst, np.clip(a, 0, 255).astype(np.uint8)); print('written', dst)

if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
