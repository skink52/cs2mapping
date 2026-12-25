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


def picture(n=256, lumps=170, seed=547):
    """a bed of burnt-down coal from above: small dark lumps under grey ash, and a dull red glow only here and there, deep between them. Repeats without a seam.
    The first picture (v13, v14) had bright orange in every gap and read as lava"""
    r = np.random.default_rng(seed); p = r.random((lumps, 2)); ash = r.random(lumps); y, x = np.mgrid[0:n, 0:n] / n; d = np.empty((lumps, n, n))
    for i, (a, b) in enumerate(p): u, v = np.abs(x - a), np.abs(y - b); d[i] = np.hypot(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) * r.uniform(.85, 1.2)
    o = np.argsort(d, 0)[:2]; near = np.take_along_axis(d, o, 0); gap = np.clip((near[1] - near[0]) * 34, 0, 1); own = ash[o[0]]; F = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    def noise(size): w = np.real(np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) / (1 + (F / size) ** 2.4))); return (w - w.min()) / np.ptp(w)
    fine, wide = noise(30), noise(3.2); c = (np.array([30, 28, 27]) + np.array([92, 88, 84]) * (np.clip(own * 1.3 - .35, 0, 1) * gap ** .7)[..., None]) * (.55 + .8 * fine[..., None]) * (.3 + .7 * gap[..., None])
    hot = (np.clip((wide - .56) * 4.2, 0, 1) * (1 - gap) ** 1.3)[..., None]; warm = (np.clip((wide - .5) * 3.0, 0, 1) * .3 * gap)[..., None]
    return np.clip(c + np.array([176, 44, 10]) * hot + np.array([70, 16, 6]) * warm, 0, 255).astype('uint8')


if __name__ == '__main__':
    from PIL import Image
    os.makedirs(os.path.dirname('%s/%s' % (OUT, NAME)), exist_ok=True); Image.fromarray(picture()).save('%s/%s_color.png' % (OUT, NAME)); open('%s/%s.vmat' % (OUT, NAME), 'w', newline='\n').write(VMAT); print('written:', OUT)
