// mock_lab.mjs: a stand-in for CS2's point_script API with just enough engine to run the BUILT lab script: 64 ticks a second, bots with
// gravity, friction and yard collision, hulls as oriented boxes, damage, chat, commands, outputs, a physics body.
// The approach (run the real file, only d.ts names exist, fail on any exception, check inputs) follows cs2mapping
// projects/monsoon-cs2/test/mock.mjs and create/test/mock_point_script.mjs (639067b9 / c4055386), cut down and written anew for vehicles.
//
// ENGINE PROFILES test the lab's VERDICTS. They do not claim how CS2 behaves; that is what the lab is for.
//   ideal       a hull that would overlap a player pushes him out; bullets report props
//   sticky      a moving hull that blocks players holds whoever it touches (E2: solid and solidpush must FAIL)
//   noexcl      sticky, and interactExclude is ignored
//   deaf        no bullet or damage report for props
//   localframe  Move on a child takes position and angles relative to its parent
//   frozenbots  bots ignore every velocity
//   nocheats    bot_stop and bot_zombie are refused; awake bots walk about
//   keyignored  ideal, but interactExclude does nothing: a kind engine that pushes players out, so only the probe before E2 can tell
//   stopdeaf    with bot_stop 1 bots ignore every velocity; with bot_zombie 1 they obey it
//   turretlag   a child's or a turret's Move shows one tick later than the hull's (E4 must see it)
//   deadballs   shell props never move (G6 must see it)
//   onebad      ideal, but one bot ignores every velocity (the control leaves him out)
// Options: warmup: true = the map starts in a warm-up that ends on mp_warmup_end with a new round. Bots stay away until bot_join_after_player is 0 or a player is in.
// AI-generated (Claude) for skink52. Simulated only.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadYard, trace as yardTrace, topAt } from './mock_world.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
export const PROFILES = ['ideal', 'sticky', 'noexcl', 'deaf', 'localframe', 'frozenbots', 'nocheats', 'keyignored', 'stopdeaf', 'turretlag', 'deadballs', 'onebad'];
const DTS = fs.readFileSync((process.env.CS2MAPPING || 'C:/source1/cs2mapping') + '/create/test/point_script.d.ts', 'utf8');
const D2R = Math.PI / 180, TICK = 1 / 64;
const V = (x, y, z) => ({ x, y, z }), C = (a) => ({ x: a.x, y: a.y, z: a.z });
const fin = (...n) => n.every((v) => typeof v === 'number' && Number.isFinite(v));
const len = (a) => Math.hypot(a.x, a.y, a.z);

/** enums straight from the typings, so a wrong name is undefined here as in CS2 */
function enumsOf(dts) {
    const out = {};
    for (const m of dts.matchAll(/export enum (\w+) \{([\s\S]*?)\n {4}\}/g)) {
        const e = {}; let next = 0;
        for (const raw of m[2].replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '').split(',')) {
            const q = raw.trim(); if (!q) continue;
            const [k, v] = q.split('=').map((x) => x.trim()); if (v !== undefined) next = new Function('return ' + v)(); e[k] = next++;
        }
        out[m[1]] = e;
    }
    return out;
}
const ENUMS = enumsOf(DTS);
export const Keys = ENUMS.CSInputs, Move = ENUMS.CSMoveType, Cam = ENUMS.CustomCameraMode;
/** inputs the lab may fire, by class; all are in the installed FGDs or in cs2mapping's in-game notes, except SetFogController (probe G4) */
const INPUTS = {
    prop: ['EnableCollision', 'DisableCollision', 'Skin', 'SetAnimationLooping', 'SetPlaybackRate', 'EnableMotion', 'DisableMotion', 'Wake'], info_particle_system: ['Start', 'Stop'],
    point_soundevent: ['StartSound', 'StopSound'], point_worldtext: ['SetMessage'], player: ['SetFogController'],
};
const COMMANDS = ['mp_warmup_end', 'mp_freezetime', 'mp_roundtime', 'mp_ignore_round_win_conditions', 'mp_autoteambalance', 'mp_limitteams', 'mp_respawn_on_death_t', 'mp_respawn_on_death_ct',
    'bot_difficulty', 'bot_quota_mode', 'bot_quota', 'sv_infinite_ammo', 'mp_timelimit', 'mp_maxrounds', 'mp_autokick', 'bot_join_after_player', 'bot_auto_vacate', 'bot_stop', 'bot_zombie', 'mp_restartgame', 'fov_cs_debug', 'say'];
const CLIENT = /^play sounds\/[a-z0-9_/]+$/;                                // what the lab sends to one client (E9)

export function basis(a) {
    const p = a.pitch * D2R, y = a.yaw * D2R, r = a.roll * D2R, cp = Math.cos(p), sp = Math.sin(p), cy = Math.cos(y), sy = Math.sin(y), cr = Math.cos(r), sr = Math.sin(r);
    return { f: V(cp * cy, cp * sy, -sp), l: V(sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, sr * cp), u: V(cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp) };
}
const out3 = (o, B, p) => V(o.x + B.f.x * p.x + B.l.x * p.y + B.u.x * p.z, o.y + B.f.y * p.x + B.l.y * p.y + B.u.y * p.z, o.z + B.f.z * p.x + B.l.z * p.y + B.u.z * p.z);
const in3 = (o, B, p) => { const d = V(p.x - o.x, p.y - o.y, p.z - o.z), k = (n) => n.x * d.x + n.y * d.y + n.z * d.z; return V(k(B.f), k(B.l), k(B.u)); };
function anglesOf(B) {
    const cp = Math.hypot(B.f.x, B.f.y);
    return { pitch: Math.atan2(-B.f.z, cp) / D2R, yaw: Math.atan2(B.f.y, B.f.x) / D2R, roll: Math.atan2(B.l.z, B.u.z) / D2R };
}
// real collision of the stand-in models (yard notes): the hull sits 24 above the ground
const SHAPE = { apc: { x0: -142, x1: 142, y: 65, z0: 24, z1: 88 }, mon: { x0: -129, x1: 135, y: 65, z0: 20, z1: 74 }, tur: { x0: -49, x1: 49, y: 40, z0: 0, z1: 36 } };

export function makeEngine(opt = {}) {
    const o = Object.assign({ script: path.join(ROOT, 'out/mg_tanklab.js'), profile: 'ideal', dedicated: true }, opt), yard = loadYard();
    const prof = o.profile, STICKY = prof === 'sticky' || prof === 'noexcl';
    const defs = JSON.parse(fs.readFileSync(path.join(ROOT, 'entities.json'), 'utf8'));
    const E = { time: 1, tick: 0, log: [], problems: [], errors: [], cvars: { bot_stop: 0, bot_zombie: 0, bot_quota: 0, bot_join_after_player: '1', mp_teamname_1: '' }, warm: !!o.warmup, asked: new Set(), sent: new Set(), players: [], ents: [], hooks: {}, think: null, thinkAt: Infinity, inputs: {}, calls: {}, yard, projectiles: 0 };
    const bad = (s) => { if (E.problems.length < 60 && !E.problems.includes(s)) E.problems.push(s); };
    const later = []; let connId = 1; const conns = new Map();
    const fire = (name, ev) => { for (const cb of E.hooks[name] || []) { try { const r = cb(ev); if (r !== undefined) return r; } catch (e) { E.errors.push(name + ': ' + e.stack); } } return undefined; };

    // ---------------------------------------------------------------- entities
    const num = (w, who) => { for (const k of ['position', 'velocity', 'angularVelocity']) if (w[k] && !fin(w[k].x, w[k].y, w[k].z)) { bad(who + ': bad ' + k); return false; } if (w.angles && !fin(w.angles.pitch, w.angles.yaw, w.angles.roll)) { bad(who + ': bad angles'); return false; } return true; };
    class Entity {
        constructor(cls, name, pos, ang) { this._c = cls; this._n = name || ''; this._p = pos || V(0, 0, 0); this._a = ang || { pitch: 0, yaw: 0, roll: 0 }; this._v = V(0, 0, 0); this._ok = true; this._hp = 0; this._parent = undefined; this._w = null; this._solid = null; this._col = false; }
        _live(f) { if (!this._ok) { bad('call ' + f + ' on a removed entity ' + (this._n || this._c)); throw new Error(f + ' on an invalid entity'); } E.calls[f] = (E.calls[f] || 0) + 1; }
        IsValid() { return this._ok; }
        GetAbsOrigin() { this._live('GetAbsOrigin'); return C(this._p); }
        GetAbsAngles() { this._live('GetAbsAngles'); return { ...this._a }; }
        GetAbsVelocity() { this._live('GetAbsVelocity'); return C(this._v); }
        GetLocalOrigin() { this._live('GetLocalOrigin'); return this._parent ? in3(this._parent._p, basis(this._parent._a), this._p) : C(this._p); }
        _write(kind, w) { this._live(kind); if (!num(w, kind + ' ' + (this._n || this._c))) return; this._w = Object.assign(this._w || {}, w, { kind }); (this._writes || (this._writes = {}))[kind] = ((this._writes || {})[kind] || 0) + 1; }
        Teleport(w) { this._write('Teleport', w); }
        Move(w) { this._write('Move', w); }
        GetMoveType() { return this._mt === undefined ? ENUMS.CSMoveType.WALK : this._mt; }
        SetMoveType(m) { this._live('SetMoveType'); if (typeof m !== 'number') bad('SetMoveType(' + m + ')'); this._mt = m; }
        GetClassName() { return this._c; }
        GetEntityName() { return this._n; }
        GetParent() { return this._parent; }
        SetParent(p) {
            this._live('SetParent'); if (this._w) commit(this); if (p && p._w) commit(p);
            this._parent = p; if (p) { const B = basis(p._a), M = basis(this._a), k = (v) => in3(V(0, 0, 0), B, v); this._lp = in3(p._p, B, this._p); this._lb = { f: k(M.f), l: k(M.l), u: k(M.u) }; }
        }
        GetTeamNumber() { return 0; }
        GetHealth() { this._live('GetHealth'); return this._hp; }
        SetHealth(n) { this._live('SetHealth'); this._hp = n; }
        IsAlive() { return this._hp > 0; }
        IsWorld() { return this === WORLD; }
        FireInput(c) {
            this._live('FireInput'); const g = this instanceof Pawn ? 'player' : this._c.startsWith('prop_') ? 'prop' : this._c;
            if (!(INPUTS[g] || []).includes(c.input)) { bad('input ' + c.input + ' on ' + this._c); return; }
            E.sent.add(this._c + ' ' + c.input); E.inputs[c.input] = (E.inputs[c.input] || 0) + 1; this._in = this._in || {}; this._in[c.input] = c.value;
            if (c.input === 'EnableCollision') this._col = !!this._solid; if (c.input === 'DisableCollision') this._col = false;
            if (c.input === 'EnableMotion') this._motion = true; if (c.input === 'DisableMotion') { this._motion = false; this._v = V(0, 0, 0); }
        }
        TakeDamage() { return 0; }
        Kill() { this._ok = false; }
        Remove() { this._ok = false; }
    }
    class BaseModelEntity extends Entity { SetModelScale(s) { this._live('SetModelScale'); this._scale = s; } GetModelScale() { return this._scale === undefined ? 1 : this._scale; } Glow() { this._glow = true; } Unglow() { this._glow = false; } }
    class CSWeaponBase extends BaseModelEntity { constructor(n, owner) { super(n, ''); this._o = owner; } GetOwner() { return this._o; } }
    class CustomPlayerCamera extends Entity {
        constructor(p) { super('custom_player_camera', ''); this._pl = p; this._mode = 0; this._parent = p; }
        GetPlayer() { return this._pl; }
        GetMode() { return this._mode; }
        SetMode(m) { this._live('SetMode'); if (!Object.values(ENUMS.CustomCameraMode).includes(m)) bad('camera mode ' + m); this._mode = m; }
        SetFollowConfig(c) { if (!c.followEntity || !c.followEntity._ok) bad('camera follows nothing'); this._cfg = c; }
    }
    const slotKind = { weapon_ak47: 0, weapon_awp: 0, weapon_nova: 0, weapon_glock: 1, weapon_usp_silencer: 1, weapon_knife: 2 };
    class CSPlayerPawn extends BaseModelEntity {
        constructor(c) { super('player', ''); this._ctl = c; this._cam = null; this._keys = 0; this._just = 0; this._eye = { pitch: 0, yaw: 0, roll: 0 }; this._guns = []; this._ground = false; }
        GetPlayerController() { return this._ctl; }
        GetOriginalPlayerController() { return this._ctl; }
        GetTeamNumber() { return this._ctl._team; }
        GetEyeAngles() { this._live('GetEyeAngles'); return { ...this._eye }; }
        GetEyePosition() { return V(this._p.x, this._p.y, this._p.z + 64); }
        SetEyeAngles(a) { this._live('SetEyeAngles'); if (!num({ angles: a }, 'SetEyeAngles')) return; this._eye = { pitch: a.pitch, yaw: a.yaw, roll: 0 }; this._eyeSets = (this._eyeSets || 0) + 1; }
        IsInputPressed(k) { this._live('IsInputPressed'); if (typeof k !== 'number') bad('IsInputPressed(' + k + ')'); return !!(this._keys & k); }
        WasInputJustPressed(k) { return !!(this._just & k); }
        FindWeapon(n) { return this._guns.find((w) => w._c === n); }
        FindWeaponBySlot(s) { return this._guns.find((w) => slotKind[w._c] === s); }
        DestroyWeapons() { this._live('DestroyWeapons'); for (const w of this._guns) w._ok = false; this._guns = []; }
        GiveNamedItem(n) { this._live('GiveNamedItem'); if (slotKind[n] === undefined) bad('GiveNamedItem ' + n); this._guns.push(new CSWeaponBase(n, this)); }
        IsDucked() { return false; }
        IsScoped() { return !!this._scoped; }
        GetGroundEntity() { return this._ground ? WORLD : undefined; }
        GetCustomCamera() { this._live('GetCustomCamera'); return this._cam || (this._cam = new CustomPlayerCamera(this)); }
        Reset() { this._live('Reset'); revive(this, null); }
        TakeDamage(d) { this._live('TakeDamage'); return hurt(this, d); }
        Kill() { this._hp = 1e-9; hurt(this, { damage: 1e6, damageFlags: 1 << 5 }); }
    }
    const Pawn = CSPlayerPawn;
    class CSPlayerController extends Entity {
        constructor(slot, bot, team) { super('cs_player_controller', ''); this._slot = slot; this._bot = bot; this._team = team; this._on = true; this._pawn = new Pawn(this); this._pawn._ok = true; }
        GetPlayerSlot() { return this._slot; }
        GetPlayerName() { return (this._bot ? 'Bot ' : 'Player ') + this._slot; }
        GetPlayerPawn() { return this._pawn; }
        GetTeamNumber() { return this._team; }
        IsBot() { return this._bot; }
        IsConnected() { return this._on; }
    }
    const WORLD = new Entity('worldent', 'world');

    function spawnMap() {
        for (const e of E.ents) e._ok = false; E.ents = [];
        for (const d of defs) {
            if (/^(light_|env_sky|env_combined|info_map|point_script|info_player)/.test(d.cls)) continue;
            const model = d.cls.startsWith('prop_'), e = new (model ? BaseModelEntity : Entity)(d.cls, d.name, V(...d.origin), { pitch: d.angles[0], yaw: d.angles[1], roll: d.angles[2] }), k = d.keys || {};
            if (/^tk_\w+_(hull|turret)$/.test(d.name) && (d.cls === 'prop_physics_override' || k.solid === '6')) {
                e._solid = /_turret$/.test(d.name) ? SHAPE.tur : /monument/.test(k.model) ? SHAPE.mon : SHAPE.apc; e._col = !(Number(k.spawnflags) & 256 && d.cls !== 'prop_physics_override');
                e._noPlayer = (/^player(,|$)/.test(k.interactExclude || '') && prof !== 'noexcl' && prof !== 'keyignored') || /^tk_P6_/.test(d.name);          // P6: the exclusion is inside the model
            }
            if (d.cls === 'prop_physics_override') { e._phys = true; e._motion = true; }
            e._hp = Number(k.health) || 0; E.ents.push(e);
        }
        hulls = E.ents.filter((e) => e._solid);
    }
    let hulls = [];
    const deafBot = (p) => prof === 'frozenbots' || (prof === 'stopdeaf' && E.cvars.bot_stop === '1') || (prof === 'onebad' && p._ctl._slot === 3);
    function commit(e) {                                                       // the write of this tick becomes the state
        let w = e._w; e._w = null; if (!w || !e._ok) return;
        if (prof === 'deadballs' && /^shell_/.test(e._n) && w.kind === 'Move') return;
        if (prof === 'turretlag' && /_turret$/.test(e._n) && w.kind === 'Move') { const old = e._late; e._late = w; if (!old) return; w = old; } else if (w.kind === 'Teleport') e._late = null;
        if (e._parent && !(e instanceof CustomPlayerCamera)) {
            const P = e._parent, B = basis(P._a);
            if (prof === 'localframe' && w.kind === 'Move') { if (w.position) e._lp = C(w.position); if (w.angles) e._lb = basis(w.angles); } else {
                if (w.position) e._lp = in3(P._p, B, w.position);
                if (w.angles) { const M = basis(w.angles), k = (v) => in3(V(0, 0, 0), B, v); e._lb = { f: k(M.f), l: k(M.l), u: k(M.u) }; }
            }
            ride(e); return;
        }
        const held = e instanceof Pawn && e._held && w.kind === 'Move';
        if (w.position && !held) { if (e._solid) e._sp = Math.hypot(w.position.x - e._p.x, w.position.y - e._p.y) * 64; e._p = C(w.position); }
        if (w.angles && !(e instanceof Pawn)) { if (e._solid) e._turn = Math.abs(w.angles.yaw - e._a.yaw); e._a = { pitch: w.angles.pitch, yaw: w.angles.yaw, roll: w.angles.roll }; }
        if (w.velocity && !(e instanceof Pawn && e._ctl._bot && deafBot(e))) e._v = C(w.velocity);
    }
    function ride(e) { const P = e._parent, B = basis(P._a), k = (v) => out3(V(0, 0, 0), B, v); e._p = out3(P._p, B, e._lp); e._a = anglesOf({ f: k(e._lb.f), l: k(e._lb.l), u: k(e._lb.u) }); }

    // ---------------------------------------------------------------- collision
    const obb = (e) => ({ id: e, pos: e._p, basis: basis(e._a), ...e._solid });
    const HALF = { mins: V(-16, -16, 0), maxs: V(16, 16, 72) };
    /** overlap of a player box with a hull, by the hull's yaw: 0 = none, else depth and the way out */
    function dig(p, e) {
        const s = e._solid, q = in3(e._p, basis(e._a), p), a = e._a.yaw * D2R, r = 16 * (Math.abs(Math.cos(a)) + Math.abs(Math.sin(a)));
        const D = [[s.x1 + r - q.x, 'f', 1], [q.x + r - s.x0, 'f', -1], [s.y + r - q.y, 'l', 1], [q.y + r + s.y, 'l', -1], [s.z1 - q.z, 'u', 1], [q.z + 72 - s.z0, 'd', -1]];
        let b = D[0]; for (const d of D) { if (d[0] <= 0.01) return null; if (d[0] < b[0]) b = d; } return b;
    }
    const boxFree = (p) => !yardTrace(yard, { start: p, end: V(p.x, p.y, p.z + 0.01), box: HALF, playerClip: true }).startedInSolid;
    function cast(c, extra) {
        E.calls.trace = (E.calls.trace || 0) + 1;
        if (!c || !c.start || !fin(c.start.x, c.start.y, c.start.z) || (c.end && !fin(c.end.x, c.end.y, c.end.z))) { bad('trace with a bad vector'); return { fraction: 1, end: V(0, 0, 0), didHit: false, startedInSolid: false, normal: V(0, 0, 1) }; }
        const r = yardTrace(yard, Object.assign({ start: c.start, end: c.end }, extra)), s = r.solid;
        return { fraction: r.fraction, end: r.end, didHit: r.didHit, startedInSolid: r.startedInSolid, normal: r.normal, hitEntity: !r.didHit ? undefined : s && s.id instanceof Entity ? s.id : WORLD };
    }
    const nearHulls = (a, b, list) => list.filter((e) => Math.min(a.x, b.x) - 170 < e._p.x && Math.max(a.x, b.x) + 170 > e._p.x && Math.min(a.y, b.y) - 170 < e._p.y && Math.max(a.y, b.y) + 170 > e._p.y);
    const asList = (x) => (x === undefined ? [] : Array.isArray(x) ? x : [x]);
    function line(c, more) {
        const ign = asList(c.ignoreEntity); for (const e of ign) if (!(e instanceof Entity)) bad('ignoreEntity is no entity');
        const end = c.end || c.start, ex = nearHulls(c.start, end, hulls).filter((e) => e._col && !ign.includes(e)).map(obb);
        if (!c.ignorePlayers) for (const p of live()) if (!ign.includes(p)) ex.push({ id: p, pos: p._p, basis: basis({ pitch: 0, yaw: 0, roll: 0 }), x0: -16, x1: 16, y: 16, z0: 0, z1: 72 });
        return cast(c, Object.assign({ extra: ex }, more));
    }
    function tracePlayer(c) {
        const me = c.player; if (!(me instanceof Pawn)) { bad('TracePlayer without a pawn'); throw new Error('player'); }
        const end = c.end || V(c.start.x, c.start.y, c.start.z + 0.01), ex = nearHulls(c.start, end, hulls).filter((e) => e._col && !e._noPlayer).map(obb);
        for (const p of live()) if (p !== me && Math.abs(p._p.x - c.start.x) < 300 && Math.abs(p._p.y - c.start.y) < 300 && !(p._scale < 0.1)) ex.push({ id: p, pos: p._p, basis: basis({ pitch: 0, yaw: 0, roll: 0 }), x0: -16, x1: 16, y: 16, z0: 0, z1: 72 });
        return cast({ start: c.start, end }, { box: HALF, playerClip: true, extra: ex });
    }
    const live = () => E.players.filter((c) => c._on && c._pawn._hp > 0).map((c) => c._pawn);

    function movePlayer(p) {
        if (p._mt === ENUMS.CSMoveType.NONE) { p._v = V(0, 0, 0); return; }
        const v = p._v, sp = Math.hypot(v.x, v.y);
        // which hull is on him?
        let on = null;
        for (const e of hulls) {
            if (!e._col || e._noPlayer || Math.abs(e._p.x - p._p.x) > 200 || Math.abs(e._p.y - p._p.y) > 200) continue;
            const d = dig(p._p, e); if (d) on = { e, d };
            if (STICKY && !e._phys && (e._sp > 1 || e._turn > 0.05)) { const g = Object.assign({}, e._solid); const q = in3(e._p, basis(e._a), p._p), m = 19; if (q.x > g.x0 - m && q.x < g.x1 + m && Math.abs(q.y) < g.y + m && q.z < g.z1 - 1 && q.z + 72 > g.z0) p._held = e; }
        }
        if (p._held) { const q = in3(p._held._p, basis(p._held._a), p._p), g = p._held._solid; if (!p._held._ok || q.x < g.x0 - 60 || q.x > g.x1 + 60 || Math.abs(q.y) > g.y + 60) p._held = null; else { p._v = V(0, 0, 0); return; } }
        if (on) {                                                             // the kind engine: out by the shortest way, if there is room
            const B = basis(on.e._a), n = on.d[1] === 'f' ? B.f : on.d[1] === 'l' ? B.l : B.u, k = (on.d[0] + 0.05) * on.d[2], q = V(p._p.x + n.x * k, p._p.y + n.y * k, p._p.z + n.z * k);
            if (boxFree(q)) p._p = q; else if (on.e._phys) { on.e._v = V(0, 0, 0); on.e._blockT = E.time + 0.1; }
        }
        if (p._ground && sp > 0) { const drop = Math.max(sp, 80) * 5.2 * TICK, k = Math.max(0, sp - drop) / sp; v.x *= k; v.y *= k; }
        if (p._ground && v.z <= 0 && sp < 0.01 && p._rest === p._p.x + p._p.y && !on) return;
        v.z -= 800 * TICK;
        for (const [dx, dy, dz] of [[v.x * TICK, 0, 0], [0, v.y * TICK, 0], [0, 0, v.z * TICK]]) {
            if (!dx && !dy && !dz) continue;
            const to = V(p._p.x + dx, p._p.y + dy, p._p.z + dz); let r = yardTrace(yard, { start: p._p, end: to, box: HALF, playerClip: true }), stop = r.didHit;
            if (stop && !dz && !r.startedInSolid) { const hop = V(to.x, to.y, to.z + 18); if (boxFree(hop) && boxFree(V(p._p.x, p._p.y, p._p.z + 18))) { p._p = hop; continue; } }
            if (!stop) for (const e of hulls) if (e._col && !e._noPlayer && Math.abs(e._p.x - to.x) < 200 && Math.abs(e._p.y - to.y) < 200 && !dig(p._p, e) && dig(to, e)) { stop = true; if (dz) r = { end: p._p, startedInSolid: false }; else r = { end: p._p }; break; }
            if (!stop && !dz) for (const w of live()) if (w !== p && !(w._scale < 0.1)) { const over = (q) => Math.abs(q.x - w._p.x) < 31.9 && Math.abs(q.y - w._p.y) < 31.9 && Math.abs(q.z - w._p.z) < 72; if (over(to) && !over(p._p)) { stop = true; r = { end: p._p }; break; } }
            if (stop) { if (dx) v.x = 0; if (dy) v.y = 0; if (dz) v.z = 0; if (!r.startedInSolid) p._p = C(r.end); if (dz < 0) p._ground = true; } else { p._p = to; if (dz) p._ground = false; }
        }
        p._rest = p._p.x + p._p.y;
        if (p._p.z < -400) bad('player ' + p._ctl._slot + ' fell out of the world');
    }
    const groundAt = (x, y, z) => { let b = -192; for (const s of yard.solids) if (s.tag !== 'overhead' && x >= s.mins[0] && x <= s.maxs[0] && y >= s.mins[1] && y <= s.maxs[1]) { const t = topAt(s, x, y); if (t <= z + 40 && t > b) b = t; } return b; };
    function moveBody(e) {
        if (!e._motion) return;
        const v = e._v; v.z -= 800 * TICK; const p = V(e._p.x + v.x * TICK, e._p.y + v.y * TICK, e._p.z + v.z * TICK), B = basis(e._a), s = e._solid;
        let lift = 0; for (const x of [s.x0, 0, s.x1]) for (const y of [-s.y, s.y]) { const q = out3(p, B, V(x, y, s.z0)), g = groundAt(q.x, q.y, q.z + 20); if (q.z < g) lift = Math.max(lift, g - q.z); }
        if (lift) { p.z += lift; if (v.z < 0) v.z = 0; }
        for (const x of [s.x0, 0, s.x1]) for (const y of [-s.y, s.y]) {
            const q = out3(p, B, V(x, y, 60)), c = out3(p, B, V(0, 0, 60)); if (yardTrace(yard, { start: c, end: q, playerClip: true }).didHit) { p.x = e._p.x; p.y = e._p.y; v.x = 0; v.y = 0; }
        }
        e._p = p;
    }

    // ---------------------------------------------------------------- damage, bots, rounds
    function output(e, name, value) { for (const c of conns.values()) if (c.target === e && c.output === name) { try { c.callback({ value, caller: e }); } catch (err) { E.errors.push('output: ' + err.stack); } } }
    function hurt(p, d) {
        if (!(p._hp > 0)) return 0;
        if (!fin(d.damage)) { bad('TakeDamage without a number'); return 0; }
        const ev = { player: p, damage: d.damage, damageTypes: d.damageTypes || 0, damageFlags: d.damageFlags || 0, hitGroup: 0, inflictor: d.inflictor, attacker: d.attacker, weapon: d.weapon };
        if (d.attacker instanceof Pawn && d.attacker !== p && d.attacker.GetTeamNumber() === p.GetTeamNumber() && !(ev.damageTypes & ENUMS.CSDamageTypes.VEHICLE)) return 0;       // friendly fire is off
        const r = fire('OnModifyPlayerDamage', ev); if (r && r.abort) return 0; const n = r && fin(r.damage) ? r.damage : d.damage;
        p._hp -= n; fire('OnPlayerDamage', Object.assign({}, ev, { damage: n }));
        if (p._hp <= 0) { p._hp = 0; for (const w of p._guns) w._ok = false; p._guns = []; fire('OnPlayerKill', { player: p, attacker: d.attacker }); if (E.cvars.mp_respawn_on_death_t !== '0') later.push({ at: E.time + 2, fn: () => { if (p._ok && p._ctl._on && !(p._hp > 0)) revive(p, 'spawn'); } }); }
        return n;
    }
    function revive(p, where) {
        const s = p._ctl._slot, q = yard.points['spawn_' + (p._ctl._team === 2 ? 't' : 'ct') + ((s % 32) + 1)];
        if (where || !(p._hp > 0)) p._p = V(q[0], q[1], q[2] + 2);
        p._hp = 100; p._v = V(0, 0, 0); p._w = null; p._ground = false; p._held = null; if (!p._guns.length) for (const w of ['weapon_glock', 'weapon_knife']) p._guns.push(new CSWeaponBase(w, p));
        fire('OnPlayerReset', { player: p });
    }
    function join(bot, team) {
        let slot = 0; while (E.players.some((c) => c._slot === slot && c._on)) slot++;
        const c = new CSPlayerController(slot, bot, team); E.players = E.players.filter((x) => x._slot !== slot); E.players.push(c); E.players.sort((a, b) => a._slot - b._slot); revive(c._pawn, 'spawn'); if (!bot) fill(); return c;
    }
    function fill() {
        const n = Number(E.cvars.bot_quota), B = () => E.players.filter((q) => q._bot && q._on); if (E.cvars.bot_join_after_player !== '0' && !E.players.some((q) => q._on && !q._bot)) return;
        while (B().length < n) { const t = B().filter((q) => q._team === 2).length; join(true, t * 2 <= B().length ? 2 : 3); } while (B().length > n) leave(B().pop());
    }
    function round() {
        spawnMap(); for (const c of E.players) if (c._on) { c._pawn._hp = 100; revive(c._pawn, 'spawn'); } fire('OnRoundStart');
    }
    function command(s) {
        const m = s.trim().split(/\s+/), c = m[0]; if (!COMMANDS.includes(c)) { bad('command ' + s); return; }
        if (c === 'say') { E.said = (E.said || 0) + 1; if (E.time - (E.saidAt === undefined ? -9 : E.saidAt) < 0.99) bad('two chat lines within a second'); if (E.inChat) bad('say inside a chat callback is lost'); E.saidAt = E.time; later.push({ at: E.time, fn: () => E.chat(s.trim().slice(4)) }); return; } if (prof === 'nocheats' && /^bot_(stop|zombie)$/.test(c)) return; E.cvars[c] = m[1];
        if (c === 'mp_warmup_end' && E.warm) { E.warm = false; later.push({ at: E.time + 1, fn: round }); }
        if (c === 'bot_quota' || c === 'bot_join_after_player') fill();
        if (c === 'mp_restartgame') later.push({ at: E.time + Number(m[1]), fn: round });
    }
    function leave(c) { c._on = false; c._pawn._ok = false; if (c._pawn._cam) c._pawn._cam._ok = false; fire('OnPlayerDisconnect', { playerSlot: c._slot }); }
    function bullet(from, dir, p, w) {                                         // a bot's shot, all the way through the events
        const r = line({ start: from, end: V(from.x + dir.x * 4000, from.y + dir.y * 4000, from.z + dir.z * 4000), ignoreEntity: [p] });
        if (!r.didHit) return; const h = r.hitEntity;
        if (h !== WORLD && !(h instanceof Pawn) && prof === 'deaf') return;
        fire('OnBulletImpact', { weapon: w, position: r.end, hitEntity: h });
        if (h instanceof Pawn) hurt(h, { damage: 30, damageTypes: 2, attacker: p, inflictor: p, weapon: w }); else if (h._solid && h._hp > 0) { h._hp -= 30; output(h, 'OnTakeDamage'); output(h, 'OnHealthChanged', h._hp); }
    }
    function brain(c, i) {                                                     // bots shoot when awake, armed and somebody of the other side is near
        const p = c._pawn; if (prof === 'nocheats' && c._bot && p._mt !== ENUMS.CSMoveType.NONE) { p._v.x = 150 * Math.cos(i + E.time); p._v.y = 150 * Math.sin(i + E.time); }
        if (!c._bot || E.cvars.bot_stop === '1' || E.cvars.bot_zombie === '1' || prof === 'frozenbots' || (E.tick + i * 3) % 7) return; const w = p._guns.find((g) => g._c === 'weapon_ak47'); if (!w) return;
        const T = live().filter((q) => q.GetTeamNumber() !== p.GetTeamNumber() && Math.hypot(q._p.x - p._p.x, q._p.y - p._p.y) < 1500); if (!T.length) return;
        const t = T[(E.tick >> 4) % T.length], from = V(p._p.x, p._p.y, p._p.z + 64), k = (E.tick * 13 + i * 7) % 11 - 5, d = V(t._p.x - from.x, t._p.y - from.y + k * 4, t._p.z + 40 - from.z + k * 5), n = len(d) || 1;
        p._eye = { pitch: -Math.asin(d.z / n) / D2R, yaw: Math.atan2(d.y, d.x) / D2R, roll: 0 };
        fire('OnGunFire', { weapon: w }); bullet(from, V(d.x / n, d.y / n, d.z / n), p, w);
    }

    // ---------------------------------------------------------------- the module the script imports
    const strict = (o2, name) => new Proxy(o2, { get(t, k) { if (typeof k === 'string' && !(k in t)) { bad(name + '.' + k + ' is not in the mock'); if (!new RegExp('\\b' + k + '\\s*[(<]').test(DTS)) bad(name + '.' + k + ' is not in point_script.d.ts'); } return t[k]; } });
    const Inst = {
        SetThink: (f) => { E.think = f; }, SetNextThink: (t) => { E.thinkAt = t; }, GetGameTime: () => E.time, OnScriptReload: (c) => { E.reload = c; },
        OnScriptInput: (n, f) => { if (E.scriptIn[n]) bad('input ' + n + ' registered twice'); E.scriptIn[n] = f; }, IsDedicatedServer: () => o.dedicated, GetMapName: () => 'mg_tanklab', GetGameType: () => 3, GetGameMode: () => 0,
        GetAllPlayerControllers: () => E.players.slice(), GetPlayerController: (s) => E.players.find((c) => c._slot === s && c._on), TraceLine: (c) => line(c), TraceSphere: (c) => line(c, { radius: c.radius }), TraceBox: (c) => line(c, { box: { mins: c.mins, maxs: c.maxs } }), TracePlayer: tracePlayer,
        TraceBullet: (c) => {
            if (!(c.shooter instanceof Pawn)) bad('TraceBullet without a shooter'); const r = line({ start: c.start, end: c.end, ignoreEntity: [c.shooter] }); if (!r.didHit) return [];
            if (prof === 'deaf' && r.hitEntity !== WORLD && !(r.hitEntity instanceof Pawn)) return []; return [{ hitEntity: r.hitEntity, damage: c.damage || 100, position: r.end, hitGroup: 0 }];
        },
        SpawnGrenadeProjectile: (c) => { E.projectiles++; return { Detonate() { boomAt(c.position); } }; },
        DebugScreenText: () => {}, DebugLine: (c) => { if (!fin(c.start.x, c.end.x, c.end.z)) bad('DebugLine'); }, DebugSphere: (c) => { if (!fin(c.center.x, c.center.y, c.center.z, c.radius)) bad('DebugSphere'); }, DebugBox: () => {},
    };
    function boomAt(p) {
        for (const q of live()) { const d = Math.hypot(q._p.x - p.x, q._p.y - p.y, q._p.z + 36 - p.z); if (d < 300) hurt(q, { damage: 98 * (1 - d / 300), damageTypes: ENUMS.CSDamageTypes.BLAST }); }
        if (prof !== 'deaf') for (const e of hulls) if (Math.hypot(e._p.x - p.x, e._p.y - p.y) < 250) { output(e, 'OnTakeDamage'); }
    }
    for (const k of ['OnActivate', 'OnPlayerConnect', 'OnPlayerActivate', 'OnPlayerDisconnect', 'OnPlayerReset', 'OnPlayerTeamChanged', 'OnRoundStart', 'OnRoundEnd', 'OnModifyPlayerDamage', 'OnPlayerDamage', 'OnPlayerKill', 'OnPlayerChat', 'OnGunFire', 'OnBulletImpact', 'OnGrenadeThrow']) Inst[k] = (f) => { (E.hooks[k] || (E.hooks[k] = [])).push(f); };
    const Cons = { Log: (s) => { E.log.push(String(s)); if (o.echo) console.log(s); }, ServerCommand: (s) => command(s), GetConvarString: (n) => { if (n !== 'mp_teamname_1') bad('convar ' + n + ' is not known to the mock'); return E.cvars[n]; }, ClientCommand: (s, c) => { if (!Number.isInteger(s) || !E.players.some((q) => q._slot === s && q._on)) bad('ClientCommand to slot ' + s); if (!CLIENT.test(c)) bad('client command ' + c); E.clientSent = (E.clientSent || 0) + 1; }, RegisterCheatCommand: (n, f) => { E.cheats[n] = f; } };
    const Ents = {
        FindByName: (n) => { E.asked.add(n); return E.ents.filter((e) => e._ok && e._n === n); }, FindByClass: (c) => E.ents.filter((e) => e._ok && e._c === c), FireInput: (c) => { for (const e of E.ents) if (e._ok && e._n === c.name) e.FireInput(c); },
        ConnectOutput: (c) => { if (!c.target || !c.target._ok || typeof c.callback !== 'function') bad('ConnectOutput'); const id = connId++; conns.set(id, c); return id; }, DisconnectOutput: (id) => { conns.delete(id); },
    };
    E.scriptIn = {}; E.cheats = {}; E.conns = conns;
    const classes = { Entity, BaseModelEntity, CSWeaponBase, CSPlayerPawn, CSPlayerController, CustomPlayerCamera };
    for (const [n, K] of Object.entries(classes)) for (const m of Object.getOwnPropertyNames(K.prototype)) if (m !== 'constructor' && !m.startsWith('_') && !new RegExp('\\b' + m + '\\(').test(DTS)) bad('mock ' + n + '.' + m + ' is not in point_script.d.ts');
    const MOD = Object.assign({ Instance: strict(Inst, 'Instance'), Console: strict(Cons, 'Console'), Entities: strict(Ents, 'Entities'), GameRules: strict({ IsWarmupPeriod: () => E.warm }, 'GameRules') }, classes, ENUMS);

    // ---------------------------------------------------------------- running it
    function load(text) {
        const m = /^import \{([^}]*)\} from "cs_script\/point_script";$/m.exec(text); if (!m) throw new Error('no import line');
        const names = m[1].split(',').map((x) => x.trim()).filter(Boolean); for (const n of names) if (!(n in MOD)) bad('import ' + n);
        E.api = new Function(...names, '"use strict";' + text.replace(m[0], '') + '\n;return { TankCore, ApplyA, ApplyE, Seats, Gunship, LabExp, lab, labTank, labCommand };')(...names.map((n) => MOD[n]));
    }
    E.text = fs.readFileSync(o.script, 'utf8'); if (o.patch) E.text = o.patch(E.text);
    E.reloadScript = () => {                                                   // as in tools: before(), all callbacks gone, the file again, after()
        const mem = E.reload && E.reload.before ? E.reload.before() : undefined; E.hooks = {}; E.scriptIn = {}; E.cheats = {}; conns.clear(); load(E.text); if (E.reload && E.reload.after) E.reload.after(mem);
    };
    E.step = () => {
        E.tick++; E.time = Math.round((E.time + TICK) * 1e6) / 1e6;
        for (const c of E.players) if (c._on) c._pawn._just = c._pawn._keys & ~(c._pawn._was || 0);
        E.players.forEach((c, i) => { if (c._on && c._pawn._hp > 0) { movePlayer(c._pawn); brain(c, i); } });
        for (const e of hulls) if (e._phys) moveBody(e);
        for (let i = later.length - 1; i >= 0; i--) if (E.time >= later[i].at) later.splice(i, 1)[0].fn();
        if (E.think && E.time >= E.thinkAt - 1e-9) { E.thinkAt = Infinity; try { E.think(); } catch (e) { E.errors.push('think: ' + e.stack); } if (E.thinkAt === Infinity) bad('the think did not schedule itself'); }
        for (const e of hulls) { e._sp = 0; e._turn = 0; }
        for (const e of E.ents) if (e._w && !e._parent) commit(e);
        for (const e of E.ents) if (e._parent) { if (e._w) commit(e); else if (e._ok) ride(e); }
        for (const c of E.players) { if (c._pawn._w) commit(c._pawn); if (c._pawn._cam && c._pawn._cam._w) commit(c._pawn._cam); c._pawn._was = c._pawn._keys; }
    };
    E.run = (s, until) => { const n = Math.round(s * 64); for (let i = 0; i < n; i++) { E.step(); if (until && until()) return true; } return !until; };
    E.chat = (text, c) => { E.inChat = true; const r = fire('OnPlayerChat', { player: c, text, team: 0 }); E.inChat = false; return r; };
    E.join = join; E.leave = leave; E.ent = (n) => E.ents.find((e) => e._ok && e._n === n); E.keys = (c, k) => { c._pawn._keys = k; }; E.fire = fire; E.command = command; E.hurt = hurt; E.Keys = Keys;
    E.exceptions = () => E.errors.concat(E.log.filter((l) => /exception in|righted/.test(l)));
    spawnMap(); load(E.text); fire('OnActivate'); return E;
}
