"""Wet October ground (23 Dec 2026): the ground materials and the crater water, staged in out/step36/addon and out/addon, with the deploy list out/step36/deploy_files.txt.
usage: python tools/build_step36.py [--less-red]            about a minute; no compile, nothing written outside out/
  --less-red   the spare earth colour (LESS below), if the mud looks too red in CS2: the same file names, so run it again and force-compile out/step36/force_compile.txt; the map needs no new paint
Everything is made in out/step36/new and swapped in at the end: if a source is missing, or the 3D skybox was already painted and there is no unpainted one, it stops and the last good output stays
Why: in the CS2 pictures of 23 Dec 2026 the ground's red / blue was .74 although mud colour x light gives 1.2: about half of what the ground sent to the eye was a colourless sheen that takes
the blue of the light: the mud was so dark and so smooth that the brown drowned in it, and every spot of the map was painted 35 % wet. The dry ground is now rougher and its brown stronger; the wet
part of the shader runs only where tools/patch_ground.py paints it (hollows, ruts, craters, the water's edge), and there it is a dark, clear puddle.
  tw/ground/tw_blend_mud_grass.vmat   (replaces step 26's) mud and October grass; tw_mud_color / tw_mud_roughness / tw_grass_color / tw_grass_roughness new, normal / height / occlusion as they were
  tw/ground/tw_mud_bank.vmat          the same text (step 28 does the same)
  tw/ground/tw_hr_ancient_blend_groundgrass01-grounddirt01-wet.vmat     our copy of Valve's blend for the ground outside the battlefield (was stock: wetness 1, mirror puddles): same grass, dirt in the mud's hue
  maps/mg_trenchwarfare_3dskybox.vmap  step 28's 3D skybox with its ground painted the same way (tools/patch_ground.py --sky), so both sides of the border keep one colour
  tw/ground/tw_crater_water.vmat      our copy of Valve's hr_aztec_water_shallow: it reflected its own cube map, the JUNGLE of Aztec, at 4 %, and the water itself was green. Now: this map's night sky with stronger clouds, a mirror
                                      at low angles, dark brown water that is darker than the mud round it from steep above
No parameter is new: every name is in Valve's own material and in the shader's feature list (csgo_environment_blend, csgo_water_fancy). Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, os, re, shutil, subprocess, sys, tempfile, zlib
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import look_lib as L, mud_brown as MB, tiny_exr              # noqa: E402
S36 = os.path.join(PROJ, 'out', 'step36'); OUT = os.path.join(S36, 'new'); DONE = os.path.join(S36, 'addon'); G = 'materials/tw/ground/'
FOREST = 'materials/de_ancient/hr_ancient_blend_groundgrass01-grounddirt01-wet.vmat'; WATER = 'materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat'; SKY = 'materials/skybox/sky_overcast_01.vmat'
NFOREST = G + 'tw_hr_ancient_blend_groundgrass01-grounddirt01-wet.vmat'; NWATER = G + 'tw_crater_water.vmat'; SKYBOX = 'maps/mg_trenchwarfare_3dskybox.vmap'      # the old names inside the new ones: check_play and check_seams tell ground and water by them
W_ = np.array([.2126, .7152, .0722])
# linear means: chosen so that mud x light + sheen is brown under the lightmap's blue (R/B .47)
MUD, DIRT, GRASS = np.array([.098, .061, .034]), np.array([.100, .064, .037]), np.array([.084, .070, .037])
LESS = (np.array([.093, .062, .038]), np.array([.096, .0645, .0415]), np.array([.0825, .070, .0395]))      # --less-red: the same brightness, about an eighth less red / blue under the night light
KEEP = dict(mud=.12, dirt=.15, grass=.25)                    # share of the old pixel's own hue (stones, roots, blades)
ROUGH = dict(mud=(.90, .55, .70), dirt=(.93, .60, .75), grass=(.93, .60, .78))   # mean, share of the old contrast, lowest
WET = dict(g_fWetnessStrength='0.35', g_fWetEdgeStrength='0.3', g_fWetEdgeSpread='0.1', g_fPuddleRoughness='0.12', g_fPuddleStrength='1.0', g_fPuddleBlendSoftness='0.1', g_fPuddleSedimentOpacity='0.35', g_vPuddleSedimentColor='[0.180000 0.135000 0.095000 0.0]')
WSET = dict(g_flReflectance='0.05', g_flFresnelExponent='2.5', g_flReflectionDistanceEffect='0.1', g_flLowEndCubeMapIntensity='3.0', g_flDebrisMin='0.0', g_flDebrisMax='0.0', g_flFoamMin='0.0', g_flFoamMax='0.0', g_flWaterRoughnessMin='0.15', g_flWaterRoughnessMax='0.15', g_flLowFreqWeight='0.02', g_flMedFreqWeight='0.06',
            g_flWavesNormalStrength='0.3', g_flWavesSpeed='0.4', g_flCausticsStrength='0.0', g_flWaterFogStrength='2.0', g_flUnderwaterDarkening='0.25', g_vWaterFogColor='[0.110000 0.086000 0.062000 1.0]', g_vWaterDecayColor='[0.560000 0.420000 0.260000 1.0]')
# the sky in the water. The shader shows it as cube x lightmap luminance (.2 in the open) x 3.0 (Valve's own value); mean of the upper half so that this is the sky as it is seen. CLOUDS: contrast, so clouds are seen in the
# small piece of sky a pond shows. The .txt beside it is Valve's for the same picture: no smaller copies, or the shader takes a blurred one
SKYLUM, CLOUDS = .095, 2.2
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, 1) ** (1 / 2.4) - .055)


def decompile(tmp, rel):
    r = subprocess.run([MB.S2V, '-i', MB.PAK, '--vpk_filepath', rel + '_c', '-o', tmp, '-d'], capture_output=True, text=True); p = os.path.join(tmp, *rel.split('/'))
    if r.returncode or not os.path.isfile(p): sys.exit('build_step36: decompile of %s failed: %s' % (rel, (r.stdout + r.stderr)[-600:]))
    return open(p, encoding='utf-8').read().replace('\r\n', '\n')
def put(rel, x):
    p = os.path.join(OUT, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
    if isinstance(x, str): open(p, 'w', encoding='utf-8', newline='\n').write(x)
    else: Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype('u1')).save(p)
def setk(t, kv):
    for k, v in kv.items():
        t, n = re.subn(r'("%s"\s+)"[^"]*"' % re.escape(k), lambda m: m.group(1) + '"%s"' % v, t)
        if n != 1: sys.exit('build_step36: %s stands %d times in the source material (1 expected): nothing written' % (k, n))
    return t
def recolour(c, mean, keep, gain=1.12):
    """every pixel keeps its lightness pattern; its hue goes to the mean's, `keep` of its own stays"""
    l = lin(c); y = (l @ W_)[..., None]; r = y / y.mean(); o = (1 - keep) * mean * np.clip(r, 0, 2.2) ** gain + keep * l * (mean @ W_) / y.mean(); return srgb(np.clip(o * (mean / o.reshape(-1, 3).mean(0)), 0, 1))
def rough(r, mean, gain, lo): return np.clip(mean + gain * (r - r.mean()), lo, 1.0)


def sky_source():
    """the 3D skybox to paint: step 28's; else the addon's; else, when that one is already painted (this step is live), the unpainted file kept from the last run, but only if the addon still holds our own output"""
    P = lambda *a: os.path.join(PROJ, 'out', *a, *SKYBOX.split('/')); done = lambda p: NFOREST.encode() in open(p, 'rb').read(); live, keep = os.path.join(L.CONTENT, *SKYBOX.split('/')), os.path.join(S36, 'sky_unpainted.vmap'); s = P('step28', 'addon')
    if os.path.isfile(s):
        if done(s): sys.exit('build_step36: %s is already painted: run build_step28.py again. Nothing was changed' % s)
        return s
    if not os.path.isfile(live): sys.exit('build_step36: no 3D skybox in out/step28 or in the addon. Nothing was changed')
    if not done(live): return live
    crc = lambda p: zlib.crc32(open(p, 'rb').read()) if os.path.isfile(p) else None
    if os.path.isfile(keep) and crc(live) == crc(P('step36', 'addon')): print('the addon holds this step\'s own skybox: painting the unpainted one kept from the last run'); return keep
    sys.exit('build_step36: the addon\'s 3D skybox is already painted and is not the last output of this step: run build_step28.py first (it makes an unpainted one), and look whether someone edited the map. Nothing was changed')


def users():
    """every vmat, ours or not, that names a picture made here: they all need a forced compile when a picture changes under the same name"""
    pics = [G + x for x in os.listdir(os.path.join(DONE, *G.split('/'))) if x.endswith('.png')]; new = {G + x for x in os.listdir(os.path.join(DONE, *G.split('/'))) if x.endswith('.vmat')}; seen = {}
    for r in [DONE] + [os.path.join(PROJ, 'out', d, 'addon') for d in os.listdir(os.path.join(PROJ, 'out')) if d.startswith('step') and d != 'step36'] + L.ROOTS:
        for d, _, fs in os.walk(os.path.join(r, 'materials')):
            for x in fs:
                p = os.path.join(d, x); k = os.path.relpath(p, r).replace(os.sep, '/')
                if x.endswith('.vmat') and k not in new and '/backups/' not in k: t = open(p, encoding='utf-8', errors='replace').read(); seen[k] = seen.get(k) or any(q in t for q in pics)
    return sorted(new | {k for k, v in seen.items() if v})


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--less-red', action='store_true'); a_ = ap.parse_args(); mud_, dirt_, grass_ = LESS if a_.less_red else (MUD, DIRT, GRASS); sky_in = sky_source()
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    tmp = tempfile.mkdtemp(prefix='step36_'); load = lambda p, m: np.asarray(Image.open(os.path.join(tmp, *p.split('/'))).convert(m), np.float32) / 255
    try:
        mud, forest, water, sky = (decompile(tmp, r) for r in (MB.STOCK_VMAT, FOREST, WATER, SKY)); T = lambda t: dict(re.findall(r'"(Texture\w+?)"\s+"(materials/[^"]+)"', t)); tm, tf, tw, rep = T(mud), T(forest), T(water), []
        def layer(t, n, kind, col):
            r = {}
            for k in ('Color', 'AmbientOcclusion', 'Height', 'Normal', 'Roughness'):
                rel = '%stw_%s_%s.png' % (G, kind, k.lower()); s = t['Texture%s%d' % (k, n)]; r['Texture%s' % k] = rel
                if k == 'Color': a = load(s, 'RGB'); b = recolour(a, col, KEEP[kind]); put(rel, b); rep.append('%s colour, linear mean %s -> %s (R/B %.2f -> %.2f)' % (kind, lin(a).reshape(-1, 3).mean(0).round(3), lin(b).reshape(-1, 3).mean(0).round(3), *(lin(q)[..., 0].mean() / lin(q)[..., 2].mean() for q in (a, b))))
                elif k == 'Roughness': a = load(s, 'L'); b = rough(a, *ROUGH[kind]); put(rel, b); rep.append('%s roughness %.2f -> %.2f' % (kind, a.mean(), b.mean()))
                else: q = os.path.join(OUT, *rel.split('/')); shutil.copyfile(os.path.join(tmp, *s.split('/')), q)
            return r
        A1, A2, A3 = layer(tm, 1, 'mud', mud_), layer(tf, 1, 'grass', grass_), layer(tf, 2, 'dirt', dirt_)
        def blend(t, a, b, note):
            t = setk(t, WET); t = setk(t, {k + '1': v for k, v in a.items()}); t = setk(t, {k + '2': v for k, v in b.items()}); t = setk(t, {'TextureTintMask1': '[1.0 1.0 1.0 0.0]', 'TextureTintMask2': '[1.0 1.0 1.0 0.0]'})
            t = re.sub(r'\n\t"MaterialLayers"\n\t\{[^}]*\}', '', t); t = re.sub(r'\n\t"MaterialLayerReferenceShaderId_\d"\t"[^"]*"', '', t)      # editor-only references to Valve's layers
            return '// mg_trenchwarfare: %s (tools/build_step36.py)\n' % note + t
        a = blend(mud, A1, A2, "Valve's groundmud03-groundgrass_01_wet: brown matt mud, October grass, wet only where it is painted"); put(MB.BLEND, a); put(G + 'tw_mud_bank.vmat', a)
        put(NFOREST, blend(forest, A2, A3, "Valve's groundgrass01-grounddirt01-wet: October grass, brown dirt, wet only where it is painted"))
        s = re.search(r'"SkyTexture"\s+"(materials/[^"]+\.exr)"', sky).group(1)
        e = tiny_exr.read(os.path.join(tmp, *s.split('/')), 2048); e = e * lin(np.array([190, 196, 205]) / 255.); y = e @ W_; h = len(y) // 2; e *= ((y / y[:h].mean()) ** (CLOUDS - 1))[..., None]; e *= SKYLUM / (e @ W_)[:h].mean(); e = np.clip(e, 0, 1); put(G + 'tw_night_sky_cube.png', srgb(e))
        put(G + 'tw_night_sky_cube.txt', '"settings"\n{\n\t"nomip"\t"1"\n}\n'); rep.append('sky cube %s: mean %s, brightest %.2f, %.2f %% cut off at white' % (e.shape, e.reshape(-1, 3).mean(0).round(3), e.max(), 100 * (e >= 1).any(-1).mean()))
        w = setk(water, WSET); kv = {'TextureLowEndCubeMap': G + 'tw_night_sky_cube.png'}
        for k, v in tw.items():
            if k == 'TextureLowEndCubeMap': continue
            rel = G + 'tw_water_%s.png' % k[7:].lower(); shutil.copyfile(os.path.join(tmp, *v.split('/')), os.path.join(OUT, *rel.split('/'))); kv[k] = rel
        put(NWATER, "// mg_trenchwarfare: Valve's hr_aztec_water_shallow with this map's night sky as its mirror, brown and without algae (tools/build_step36.py)\n" + setk(w, kv))
    finally: shutil.rmtree(tmp, ignore_errors=True)
    q = os.path.join(OUT, *SKYBOX.split('/')); os.makedirs(os.path.dirname(q))
    if subprocess.run([sys.executable, os.path.join(HERE, 'patch_ground.py'), '--sky', '--in', sky_in, '--out', q, '--targets', os.path.join(S36, 'sky.targets.json'), '--report', os.path.join(S36, 'sky.report.json')]).returncode: sys.exit('build_step36: the 3D skybox (%s) was not painted: the last output stays as it was' % sky_in)
    keep = os.path.join(S36, 'sky_unpainted.vmap')
    if os.path.normcase(sky_in) != os.path.normcase(keep): shutil.copyfile(sky_in, keep)
    if os.path.isdir(DONE): shutil.rmtree(DONE)
    os.replace(OUT, DONE); force = users()
    Ls = ['# 23 Dec 2026: wet October ground and crater water; tools/build_step36.py. Force-compile every vmat in out/step36/force_compile.txt: the ones here and the ones elsewhere that use these pictures (%s)' % ', '.join(os.path.basename(x) for x in force if not x.startswith(G))]; mb = 0
    for d, _, fs in sorted(os.walk(DONE)):
        for x in sorted(fs):
            p = os.path.relpath(os.path.join(d, x), DONE).replace(os.sep, '/'); Ls.append('%s <- out/step36/addon/%s' % (p, p)); mb += os.path.getsize(os.path.join(d, x)) / 2 ** 20
            if not p.startswith('maps/'): q = os.path.join(PROJ, 'out', 'addon', *p.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(os.path.join(d, x), q)
    open(os.path.join(S36, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(Ls) + '\n'); open(os.path.join(S36, 'force_compile.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(force) + '\n'); print('\n'.join(rep)); print('earth colour: %s; force-compile: %s' % ('less red' if a_.less_red else 'brown', ' '.join(force))); print('build_step36: %d files, %.0f MB of sources -> out/step36/deploy_files.txt' % (len(Ls) - 1, mb))


if __name__ == '__main__': main()
