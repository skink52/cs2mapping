// Draws one simulated drive through the yard as an SVG for review: top view with the hull every second, then speed, pitch and height.
//   node tools/render_drive.mjs [tour] [speed] [out.svg]      tours: yard.json "tours"; default: sbend 330 out/drive_sbend.svg
// AI-generated (Claude) for skink52. Simulated by src/tank_core.js in the mock world; not a recording of CS2.
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { loadYard, makeYardWorld } from '../test/mock_world.mjs';
const root = fileURLToPath(new URL('..', import.meta.url)), [name = 'sbend', speed = '330', out = `${root}out/drive_${name}.svg`] = process.argv.slice(2);
const T = new Function(fs.readFileSync(root + 'src/tank_core.js', 'utf8') + '\n;return TankCore;')();
const yard = loadYard(), world = makeYardWorld(yard), pts = yard.tours[name];
if (!pts) { console.error('no tour ' + name + '; there are ' + Object.keys(yard.tours).join(' ')); process.exit(1); }
const yaw = Math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0]) * 180 / Math.PI;
const t = T.makeTank('t', T.makeConfig(), { pos: { x: pts[0][0], y: pts[0][1], z: world.ground(pts[0][0], pts[0][1], 0) }, yaw }), path = T.makePath(pts), log = [];
for (let i = 0; i < 64 * 90; i++) {
  const inp = T.autopilot(t, path, { speed: Number(speed), arrive: 12 }, 1 / 64); if (inp.done) break;
  T.solve(t, inp, 1 / 64, world); log.push({ s: (i + 1) / 64, x: t.pos.x, y: t.pos.y, z: t.pos.z, yaw: t.yaw, v: t.v, p: -t.pitch, b: t.blocked });
}
const W = 1100, L = 64, R = 20, X0 = Math.min(...log.map((q) => q.x)) - 260, X1 = Math.max(...log.map((q) => q.x)) + 260, Y0 = Math.min(...log.map((q) => q.y)) - 300, Y1 = Math.max(...log.map((q) => q.y)) + 300;
const k = Math.min((W - L - R) / (X1 - X0), 560 / (Y1 - Y0)), topH = (Y1 - Y0) * k, ox = L + ((W - L - R) - (X1 - X0) * k) / 2, oy = 64, f = (v) => v.toFixed(1), px = (x) => f(ox + (x - X0) * k), py = (y) => f(oy + (Y1 - y) * k);
const H = T.DEFAULTS.hull, end = log.at(-1).s, o = [`<clipPath id="top"><rect x="${L}" y="${oy - 6}" width="${W - L - R}" height="${f(topH + 12)}"/></clipPath><g clip-path="url(#top)">`];
for (const s of yard.solids) {
  if (s.mins[2] < -100 || s.maxs[2] <= 0 || s.maxs[0] < X0 || s.mins[0] > X1 || s.maxs[1] < Y0 || s.mins[1] > Y1) continue;
  const h = s.maxs[2], c = s.tag === 'overhead' ? 'none' : s.mat === 'wall' || s.mat === 'clip' ? '#9c9c9c' : '#e4e4e4';
  o.push(`<rect x="${px(s.mins[0])}" y="${py(s.maxs[1])}" width="${f((s.maxs[0] - s.mins[0]) * k)}" height="${f((s.maxs[1] - s.mins[1]) * k)}" fill="${c}" stroke="#666666" stroke-width="0.5"><title>${s.id}, top ${h}</title></rect>`);
}
o.push(`<polyline points="${pts.map((p) => px(p[0]) + ',' + py(p[1])).join(' ')}" fill="none" stroke="#666666" stroke-dasharray="4 4"/>`);
log.forEach((q, i) => {
  if (i % 64 && i !== log.length - 1) return;
  const c = Math.cos(q.yaw * Math.PI / 180), s = Math.sin(q.yaw * Math.PI / 180), P = (x, y) => px(q.x + c * x - s * y) + ',' + py(q.y + s * x + c * y);
  o.push(`<polygon points="${P(H.x0, H.y)} ${P(H.x1, H.y)} ${P(H.x1, -H.y)} ${P(H.x0, -H.y)}" fill="#257de0" fill-opacity="0.08" stroke="#257de0"/><polyline points="${P(0, 0)} ${P(H.x1, 0)}" stroke="#257de0"><title>${f(q.s)} s, ${f(q.v)} u/s</title></polyline>`);
});
o.push(`<polyline points="${log.map((q) => px(q.x) + ',' + py(q.y)).join(' ')}" fill="none" stroke="#257de0" stroke-width="2"/></g>`);
const g = (label, key, y, lo, hi) => {
  const h = 110, a = Math.min(lo, ...log.map((q) => q[key])), b = Math.max(hi, ...log.map((q) => q[key])), Y = (v) => f(y + h - (v - a) / (b - a) * h), X = (s) => f(L + s / end * (W - L - R));
  o.push(`<text x="${L}" y="${y - 10}" fill="#191919">${label}</text>`);
  for (const v of [...new Set([a, 0, b])]) o.push(`<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#dddddd"/><text x="${L - 8}" y="${+Y(v) + 4}" text-anchor="end" fill="#666666">${Math.round(v)}</text>`);
  o.push(`<polyline points="${log.map((q) => X(q.s) + ',' + Y(q[key])).join(' ')}" fill="none" stroke="#257de0" stroke-width="2"/>`);
  if (key === 'z') for (let s = 0; s <= end; s += end > 40 ? 10 : 5) o.push(`<text x="${X(s)}" y="${y + h + 20}" text-anchor="middle" fill="#666666">${s} s</text>`);
};
const y1 = oy + topH + 50;
g('Speed (u/s)', 'v', y1, 0, 330); g('Pitch (degrees, + = nose up)', 'p', y1 + 160, -5, 5); g('Height (u)', 'z', y1 + 320, 0, 10);
const HH = Math.ceil(y1 + 470);
fs.writeFileSync(out, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${HH}" width="${W}" height="${HH}" font-family="system-ui, sans-serif" font-size="13"><rect width="100%" height="100%" fill="#ffffff"/><text x="${L}" y="26" font-size="17" fill="#191919">Simulated drive: tour ${name} at up to ${speed} u/s, ${f(end)} s</text><text x="${L}" y="46" fill="#666666">Hull drawn every second. Dashed: the path asked for. Dark grey: walls. Light grey: kerbs, ramps, low solids. Not a recording of CS2.</text>${o.join('\n')}</svg>\n`);
console.log(`${out}  ${f(end)} s, blocked ${log.filter((q) => q.b).length} ticks${path.short ? ', ended ' + f(path.short) + ' u short of the last point' : ''}`);
