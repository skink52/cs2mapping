"""ember.py: the glowing coals in the bakery's oven, one small picture painted here and an unlit material.

  python tools/gen/ember.py       writes D:/work/warfare3/own/ember/out (addon form), which tools/own_addon.py stages. Without it the oven shows the stock red lamp surface
Not seen in CS2. AI-generated (Claude) for skink52."""
import os
import numpy as np
OUT = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/ember/out'; NAME = 'materials/coldfront/props/cf_ember'
VMAT = '''// AI-generated (Claude) for skink52
Layer0
{
	shader "csgo_unlitgeneric.vfx"
	TextureColor "%s_color.png"
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	g_flModelTintAmount "0.000"
	g_bFogEnabled "1"
}
''' % NAME


def picture(n=256, lumps=70, seed=547):
    """lumps of coal seen from above: grey ash on their tops, orange in the gaps between them, repeats without a seam"""
    r = np.random.default_rng(seed); p = r.random((lumps, 2)); hot = r.random(lumps); y, x = np.mgrid[0:n, 0:n] / n; d = np.empty((lumps, n, n))
    for i, (a, b) in enumerate(p): u, v = np.abs(x - a), np.abs(y - b); d[i] = np.hypot(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    o = np.argsort(d, 0)[:2]; near = np.take_along_axis(d, o, 0); gap = np.clip((near[1] - near[0]) * 26, 0, 1); own = hot[o[0]]
    f = np.fft.fft2(r.standard_normal((n, n))); k = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n)); w = np.real(np.fft.ifft2(f / (1 + (k / 14) ** 2))); w = (w - w.min()) / np.ptp(w)
    heat = np.clip((1 - gap) ** 1.8 * .95 + own * .4 + (w - .5) * 1.0, 0, 1)[..., None]
    c = np.where(heat < .5, np.array([22, 16, 14]) + (np.array([196, 52, 10]) - [22, 16, 14]) * heat * 2, np.array([196, 52, 10]) + (np.array([255, 178, 70]) - [196, 52, 10]) * (heat * 2 - 1))
    return np.clip(c, 0, 255).astype('uint8')


if __name__ == '__main__':
    from PIL import Image
    os.makedirs(os.path.dirname('%s/%s' % (OUT, NAME)), exist_ok=True); Image.fromarray(picture()).save('%s/%s_color.png' % (OUT, NAME)); open('%s/%s.vmat' % (OUT, NAME), 'w', newline='\n').write(VMAT); print('written:', OUT)
