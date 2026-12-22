// mock_world.mjs: the mg_tanklab yard as exact geometry, for the Node tests and tools/bake_grid.mjs (CONTRACT.md section 6).
//   loadYard()                -> yard.json
//   makeYardWorld(yard)       -> World (CONTRACT 2.3, name 'mock'): ground, blocked, sweep, clearance, stats
//   trace(yard, {start, end, radius: 0, box: null, playerClip: false, extra: []}) -> {fraction, end, didHit, startedInSolid, normal, solid}
// Every solid is a convex set of planes. Growing by radius moves the planes out by it (corners stay sharp, so it is a little
// larger than a true sphere sweep); growing by a player box is exact for boxes, wedges and boxes turned in yaw.
// A mock of the yard, not of CS2: it says nothing about how the engine answers.
// AI-generated (Claude) for skink52. Simulated only.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const EPS = 1e-4;                 // touching a face is not being inside it
const CELL = 256;                 // plan index
export const UP = 128, DOWN = 128;          // the window of World.ground round zRef

export function loadYard() { return JSON.parse(fs.readFileSync(path.join(HERE, '..', 'yard.json'), 'utf8')); }

// ---------------------------------------------------------------- solids -> planes n.p <= d
/** height of a solid's top at (x, y); the point must be inside its outline */
export function topAt(s, x, y) {
    if (s.kind !== 'wedge') return s.maxs[2];
    const ax = s.rise[1] === 'x' ? 0 : 1, p = ax ? y : x, lo = s.mins[ax], hi = s.maxs[ax];
    const t = s.rise[0] === '+' ? (p - lo) / (hi - lo) : (hi - p) / (hi - lo);
    return s.mins[2] + (s.maxs[2] - s.mins[2]) * Math.max(0, Math.min(1, t));
}

/** a box solid may carry `yaw`: mins / maxs are its shape before it is turned about its centre. Its bounds on the map: */
export function boundsOf(s) {
    if (!s.yaw) return { mins: s.mins, maxs: s.maxs };
    const r = s.yaw * Math.PI / 180, c = Math.abs(Math.cos(r)), k = Math.abs(Math.sin(r)), hx = (s.maxs[0] - s.mins[0]) / 2, hy = (s.maxs[1] - s.mins[1]) / 2, mx = (s.maxs[0] + s.mins[0]) / 2, my = (s.maxs[1] + s.mins[1]) / 2;
    const X = hx * c + hy * k, Y = hx * k + hy * c; return { mins: [mx - X, my - Y, s.mins[2]], maxs: [mx + X, my + Y, s.maxs[2]] };
}
/** (x, y) in the solid's own, unturned frame */
export function intoSolid(s, x, y) {
    if (!s.yaw) return [x, y];
    const r = s.yaw * Math.PI / 180, c = Math.cos(r), k = Math.sin(r), mx = (s.maxs[0] + s.mins[0]) / 2, my = (s.maxs[1] + s.mins[1]) / 2, dx = x - mx, dy = y - my; return [mx + dx * c + dy * k, my - dx * k + dy * c];
}
const outlineHas = (s, x, y) => { const [u, v] = intoSolid(s, x, y); return u >= s.mins[0] && u <= s.maxs[0] && v >= s.mins[1] && v <= s.maxs[1]; };
/** signed distance in plan from (x, y) to a box solid's outline: negative inside */
export function planDistance(s, x, y) {
    const [u, v] = intoSolid(s, x, y), a = Math.max(s.mins[0] - u, u - s.maxs[0]), b = Math.max(s.mins[1] - v, v - s.maxs[1]);
    return a > 0 && b > 0 ? Math.hypot(a, b) : Math.max(a, b);
}

function planesOf(s) {
    const { mins: a, maxs: b } = s;
    if (s.yaw) {
        const r = s.yaw * Math.PI / 180, c = Math.cos(r), k = Math.sin(r), mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, hx = (b[0] - a[0]) / 2, hy = (b[1] - a[1]) / 2, B = boundsOf(s), P = [];
        for (const [nx, ny, h] of [[c, k, hx], [-c, -k, hx], [-k, c, hy], [k, -c, hy]]) P.push([nx, ny, 0, nx * mx + ny * my + h]);
        P.push([0, 0, -1, -a[2]], [0, 0, 1, b[2]], [-1, 0, 0, -B.mins[0]], [1, 0, 0, B.maxs[0]], [0, -1, 0, -B.mins[1]], [0, 1, 0, B.maxs[1]]);       // the last four: bevels for a grown box
        return P;
    }
    const P = [[-1, 0, 0, -a[0]], [1, 0, 0, b[0]], [0, -1, 0, -a[1]], [0, 1, 0, b[1]], [0, 0, -1, -a[2]], [0, 0, 1, b[2]]];
    if (s.kind === 'wedge') {
        const ax = s.rise[1] === 'x' ? 0 : 1, sg = s.rise[0] === '+' ? 1 : -1;
        const run = b[ax] - a[ax], h = b[2] - a[2], L = Math.hypot(run, h);
        const n = [0, 0, run / L]; n[ax] = -sg * h / L;
        const low = sg > 0 ? a[ax] : b[ax];                       // the slope passes through the low edge at the bottom
        P.push([n[0], n[1], n[2], n[ax] * low + n[2] * a[2]]);
    }
    return P;
}

/** an oriented box {id, pos:{x,y,z}, basis:{f,l,u}, x0, x1, y, z0, z1} -> planes, with its axis-aligned bounds as bevels */
function planesOfExtra(e) {
    const { f, l, u } = e.basis, o = e.pos, dot = (n, p) => n.x * p.x + n.y * p.y + n.z * p.z;
    const P = [], add = (n, k, s) => P.push([n.x * s, n.y * s, n.z * s, s * dot(n, o) + k]);
    add(f, e.x1, 1); add(f, -e.x0, -1); add(l, e.y, 1); add(l, e.y, -1); add(u, e.z1, 1); add(u, -e.z0, -1);
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (const a of [e.x0, e.x1]) for (const b of [-e.y, e.y]) for (const c of [e.z0, e.z1]) {
        const q = [o.x + f.x * a + l.x * b + u.x * c, o.y + f.y * a + l.y * b + u.y * c, o.z + f.z * a + l.z * b + u.z * c];
        for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], q[i]); hi[i] = Math.max(hi[i], q[i]); }
    }
    P.push([-1, 0, 0, -lo[0]], [1, 0, 0, hi[0]], [0, -1, 0, -lo[1]], [0, 1, 0, hi[1]], [0, 0, -1, -lo[2]], [0, 0, 1, hi[2]]);
    return P;
}

const cache = new WeakMap();
function prepared(yard) {
    let c = cache.get(yard);
    if (c) return c;
    c = { solids: yard.solids.map((s) => ({ s, P: planesOf(s), b: boundsOf(s), clip: s.tag === 'playerclip', overhead: s.tag === 'overhead' })), cells: new Map() };
    for (const q of c.solids) {
        const { mins: a, maxs: b } = boundsOf(q.s);
        for (let i = Math.floor(a[0] / CELL); i <= Math.floor(b[0] / CELL); i++) for (let j = Math.floor(a[1] / CELL); j <= Math.floor(b[1] / CELL); j++) {
            const k = i * 4096 + j; if (!c.cells.has(k)) c.cells.set(k, []); c.cells.get(k).push(q);
        }
    }
    cache.set(yard, c); return c;
}
const NONE = [];
const at = (c, x, y) => c.cells.get(Math.floor(x / CELL) * 4096 + Math.floor(y / CELL)) || NONE;

/** segment against one convex set; null = miss, else {t, n, inside}. grow(n) = how far the plane moves out */
function clip(P, s, e, radius, box) {
    let enter = -1, leave = 1, en = null, out = false;
    for (const p of P) {
        let g = radius;
        if (box) g += Math.max(-p[0] * box.mins.x, -p[0] * box.maxs.x) + Math.max(-p[1] * box.mins.y, -p[1] * box.maxs.y) + Math.max(-p[2] * box.mins.z, -p[2] * box.maxs.z);
        let d1 = p[0] * s.x + p[1] * s.y + p[2] * s.z - p[3] - g; const d2 = p[0] * e.x + p[1] * e.y + p[2] * e.z - p[3] - g;
        if (d1 > -EPS) {
            out = true;
            if (d2 >= d1 || d2 >= 0) return null;                 // parallel, leaving, or never reaches it
            d1 = Math.max(d1, 0);
            const t = d1 / (d1 - d2);
            if (t > enter) { enter = t; en = p; }
        } else if (d2 > 0) leave = Math.min(leave, d1 / (d1 - d2));
        if (enter > leave) return null;
    }
    return out ? { t: enter, n: en, inside: false } : { t: 0, n: null, inside: true };
}

export function trace(yard, o) {
    const s = o.start, e = o.end, radius = o.radius || 0, box = o.box || null, c = prepared(yard);
    const m = [0, 1, 2].map((i) => { const k = 'xyz'[i]; return radius + (box ? Math.max(Math.abs(box.mins[k]), Math.abs(box.maxs[k])) : 0) + EPS; });
    const lo = [Math.min(s.x, e.x) - m[0], Math.min(s.y, e.y) - m[1], Math.min(s.z, e.z) - m[2]], hi = [Math.max(s.x, e.x) + m[0], Math.max(s.y, e.y) + m[1], Math.max(s.z, e.z) + m[2]];
    let best = null;
    const take = (P, solid) => {
        const h = clip(P, s, e, radius, box);
        if (h && (!best || h.t < best.t || (h.inside && !best.inside))) best = { ...h, solid };
    };
    for (const q of c.solids) {
        if (q.clip && !o.playerClip) continue;
        const { mins: a, maxs: b } = q.b;
        if (a[0] > hi[0] || b[0] < lo[0] || a[1] > hi[1] || b[1] < lo[1] || a[2] > hi[2] || b[2] < lo[2]) continue;
        take(q.P, q.s);
    }
    for (const x of o.extra || NONE) take(planesOfExtra(x), x);
    const t = best ? best.t : 1;
    return {
        fraction: t, end: { x: s.x + (e.x - s.x) * t, y: s.y + (e.y - s.y) * t, z: s.z + (e.z - s.z) * t }, didHit: !!best, startedInSolid: !!best && best.inside,
        normal: best && best.n ? { x: best.n[0], y: best.n[1], z: best.n[2] } : { x: 0, y: 0, z: 0 }, solid: best ? best.solid : null,
    };
}

/** top of the highest solid at (x, y), overhead left out: what the grid bake stores. NaN outside the yard */
export function columnTop(yard, x, y) {
    let best = NaN;
    for (const q of at(prepared(yard), x, y)) {
        const s = q.s;
        if (q.overhead || !outlineHas(s, x, y)) continue;
        const t = topAt(s, x, y); if (!(t < best)) best = t;
    }
    return best;
}

// ---------------------------------------------------------------- the World of CONTRACT 2.3
export function makeYardWorld(yard) {
    const c = prepared(yard), stats = { ground: 0, blocked: 0, sweep: 0, traces: 0, hits: 0 };
    // walls for clearance(): whatever stands or lies more than 26 from the floor, by outline (ramps and pits included): a lower bound
    const walls = c.solids.filter((q) => Math.abs(q.s.maxs[2] - yard.floorZ) > 26 && !(q.s.maxs[2] < 0 && q.s.mat === 'floor')).map((q) => q.s);
    const inside = (P, x, y, z) => { for (const p of P) if (p[0] * x + p[1] * y + p[2] * z - p[3] > -EPS) return false; return true; };
    return {
        name: 'mock', stats,
        ground(x, y, zRef) {
            stats.ground++;
            // the highest top at or under zRef + 128; a column covered at that height gives the top of what covers it (the step rule refuses it)
            const lim = zRef + UP; let best = NaN;
            for (const q of at(c, x, y)) {
                const s = q.s;
                if (q.overhead || !outlineHas(s, x, y)) continue;
                const t = topAt(s, x, y);
                if (s.mins[2] <= lim && !(t < best)) best = t;
            }
            return best < zRef - DOWN ? NaN : best;
        },
        blocked(x, y, z) {
            stats.blocked++;
            for (const q of at(c, x, y)) if (inside(q.P, x, y, z)) return true;
            return false;
        },
        sweep(ax, ay, az, bx, by, bz, radius) {
            stats.sweep++;
            const h = trace(yard, { start: { x: ax, y: ay, z: az }, end: { x: bx, y: by, z: bz }, playerClip: true, radius: radius || 0 });
            if (h.didHit) stats.hits++;
            return h.fraction;
        },
        clearance(x, y) {
            let d = Infinity;
            for (const s of walls) {
                d = Math.min(d, planDistance(s, x, y));
            }
            return Math.max(0, d);
        },
    };
}
