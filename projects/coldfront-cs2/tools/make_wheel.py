"""make_wheel.py: two materials for the mill's stock wheel, at Valve's own paths.

  python tools/make_wheel.py          write them into <OUT> (tools/own_addon.py takes them from there: source 'wheel')

models/props/de_inferno/hr_i/water_wheel/water_wheel.vmdl is still in pak01, but two textures of each of its two materials are not (found 29 Dec 2026 in the map's
compile log: "Failed loading resource ... returning error texture"; create/refcheck.py finds such models). A file of the addon at the same path comes before CS2's own.
The wood and rust are the pictures of tools/gen/ground_own.py that the axle and the race use. The wheel is unwrapped once over 667 u, grain along v: wood every
133 u, rust every 111 u of the model, the scales Valve's materials have. AI-generated (Claude) for skink52."""
import os
OUT = os.environ.get('CF_WHEEL_OUT', 'F:/CS2Offload/coldfront_extras_20261229/wheel/addon'); AT = 'materials/models/props/de_inferno/hr_i/water_wheel/'
MATS = {'water_wheel': ('cf_wood2_3a2c24', 'cf_wood2', 5, 'wood'), 'metal': ('cf_rust_4a3a30', 'cf_rust', 6, 'metal')}
FORM = '''// %(name)s: takes the place of CS2's own, whose textures are gone (tools/make_wheel.py, AI-generated)

Layer0
{
	shader "csgo_complex.vfx"

	F_SPECULAR 1
	TextureAmbientOcclusion "materials/coldfront/ground/%(set)s_ao.png"
	g_flModelTintAmount "1.000"
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	TextureColor "materials/coldfront/ground/%(color)s_color.png"
	g_bFogEnabled "1"
	g_flMetalness "0.000"
	TextureNormal "materials/coldfront/ground/%(set)s_normal.png"
	TextureRoughness "materials/coldfront/ground/%(set)s_rough.png"
	g_nScaleTexCoordUByModelScaleAxis "0"
	g_nScaleTexCoordVByModelScaleAxis "0"
	g_vTexCoordOffset "[0.000 0.000]"
	g_vTexCoordScale "[%(scale).3f %(scale).3f]"
	SystemAttributes
	{
		PhysicsSurfaceProperties "%(surf)s"
	}
}
'''


def main():
    os.makedirs('%s/%s' % (OUT, AT), exist_ok=True)
    for n, (c, s, k, p) in MATS.items():
        with open('%s/%s%s.vmat' % (OUT, AT, n), 'w', encoding='utf8', newline='\n') as f: f.write(FORM % dict(name=n, set=s, color=c, scale=k, surf=p))
        print(AT + n + '.vmat')


if __name__ == '__main__': main()
