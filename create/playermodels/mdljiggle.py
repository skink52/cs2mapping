"""GMod (Source 1) $jigglebone settings read from a compiled .mdl (v44-49): {bone name: {field: value}}; angles in degrees.
usage: python mdljiggle.py <model.mdl>"""
import struct, sys, math
FIELDS = ('flags length tip_mass yaw_stiffness yaw_damping pitch_stiffness pitch_damping along_stiffness along_damping angle_limit '
          'min_yaw max_yaw yaw_friction yaw_bounce min_pitch max_pitch pitch_friction pitch_bounce base_mass base_stiffness base_damping '
          'base_min_left base_max_left base_left_friction base_min_up base_max_up base_up_friction base_min_forward base_max_forward '
          'base_forward_friction boing_impact_speed boing_impact_angle boing_damping_rate boing_frequency boing_amplitude').split()
FLAG = {1: 'flexible', 2: 'rigid', 4: 'yaw_constraint', 8: 'pitch_constraint', 16: 'angle_constraint', 32: 'length_constraint',
        64: 'base_spring', 128: 'boing'}
ANG = {'angle_limit', 'min_yaw', 'max_yaw', 'min_pitch', 'max_pitch', 'boing_impact_angle'}


def read(path):
    b = open(path, 'rb').read()
    if b[:4] != b'IDST': return {}
    nb, bi = struct.unpack_from('<ii', b, 156); out = {}
    for i in range(nb):
        o = bi + i * 216
        pt, pi = struct.unpack_from('<ii', b, o + 164)
        if pt != 5: continue
        ni = struct.unpack_from('<i', b, o)[0]; name = b[o + ni:b.index(b'\0', o + ni)].decode('latin1')
        par = struct.unpack_from('<i', b, o + 4)[0]
        v = struct.unpack_from('<i34f', b, o + pi); d = dict(zip(FIELDS, v))
        for k in ANG: d[k] = math.degrees(d[k])
        d['kind'] = [n for f, n in FLAG.items() if d['flags'] & f]
        pn = struct.unpack_from('<i', b, bi + par * 216)[0] if par >= 0 else 0
        d['parent'] = b[bi + par * 216 + pn:b.index(b'\0', bi + par * 216 + pn)].decode('latin1') if par >= 0 else None
        out[name] = d
    return out


if __name__ == '__main__':
    for n, d in read(sys.argv[1]).items():
        print(n, '<-', d['parent'], d['kind'], ' '.join('%s=%.3g' % (k, d[k]) for k in FIELDS[1:] if k in d and d[k] and not k.startswith(('base', 'boing'))))
