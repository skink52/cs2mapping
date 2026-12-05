"""Loading-screen camera shots for one converted 1.6 map, from its _gen/maps.json: T spawn, CT spawn, bomb site A.

usage: python3 tools/shots.py <addon out>/_gen/maps.json        prints the JSON list preview/shot.py takes
Uses the lowest copy of the map (stacked arenas share x and y). Eye height 64 over a spawn's feet.
"""
import sys, json, math

maps = sorted(json.load(open(sys.argv[1]))['maps'], key=lambda m: m['offset'][2])
m = maps[0]
t, ct = m['spawns']['T'][0], m['spawns']['CT'][0]
shots = [{'x': t[0], 'y': t[1], 'z': t[2] + 64, 'yaw': t[3], 'pitch': 0, 'fov': 85},
         {'x': ct[0], 'y': ct[1], 'z': ct[2] + 64, 'yaw': ct[3], 'pitch': 0, 'fov': 85}]
if m['sites']:
    s = m['sites'][0]
    c = [(a + b) / 2 for a, b in zip(s['mins'], s['maxs'])]
    # from 300 units on the CT side of the site, up high, looking at it
    dx, dy = ct[0] - c[0], ct[1] - c[1]
    d = math.hypot(dx, dy) or 1
    x, y, z = c[0] + dx / d * 300, c[1] + dy / d * 300, s['mins'][2] + 200
    yaw = math.degrees(math.atan2(c[1] - y, c[0] - x))
    shots.append({'x': round(x), 'y': round(y), 'z': round(z), 'yaw': round(yaw), 'pitch': 20, 'fov': 85})
print(json.dumps(shots))
