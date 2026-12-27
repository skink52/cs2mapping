// 30_state: per-player records, mortar crews, shells in flight, counters

// ------------------------------------------------------------------ state
const players = new Map();   // slot -> P
const SPAWN_WAIT = Math.max(0.2, CONFIG.UNIFORM_DELAY);   // no model change this soon after a spawn (at least 0.2 s: docs/creation/map-server-hooks.md)
let genNext = 1;             // a new number for every new player record: credit checks that a slot still holds the same player
function P(slot) {
  let p = players.get(slot);
  if (!p) {
    p = { slot, gen: genNext++, role: null, team: 0, crew: -1, seat: "", deployAt: 0, deployed: false, first: true, streak: 0, kills: 0, upgraded: false,
          pref: "", carrying: false, inSight: false, u: 0.5, v: 0.3, prevKeys: 0, lives: 0, merit: 0, flown: 0, toastUntil: 0, bannerUntil: 0, infoUntil: 0,
          healing: false, mortarKills: 0, hud: new Map(), uniformAt: now() + SPAWN_WAIT, uniformDone: false, lookRole: "", lookTeam: 0, lookKeep: false, lookFresh: false,   // 50_roles uniform()
          bot: false, sane: false, lastActive: 0, inputAt: now(), lastEye: undefined, sortie: false, firedAt: -99,
          aiRole: "", aiFly: undefined, anchor: undefined, outT: 0, checkAt: 0, lastCombat: -99, lastFight: -99, roleSwapAt: -99, rifle: "", gunAt: 0,
          ctl: undefined, blockedLogAt: -99, blockedQuiet: 0,
          hc: -1, hudTxt: 0, rs: 0, rk: 0, rraid: 0, rmortar: 0, rair: 0, raiding: false, raidWarnAt: -99, spikeK: -1, spikeT: 0,
          stay: CONFIG.LOBBY_FIRST, roomAt: now(), roomOk: false, strays: 0, usedCam: false, stowNades: undefined,      // 50_roles: his stay in the briefing room
          raidN: 0, raidHeld: false, fought: 0, foughtAt: 0,   // 35_server: raid ticks that count this round, inside since the last one; the side he fights for, since when
          wear: null, wearOk: false, wearAsks: 0, wearAt: -99, wearNo: new Set() };   // 36_shop: role -> item id (null = no answer yet); asked how often, when; told back   // this round's front score (80_score)   // ctl: whose record this is (90_main claim); the guard's console throttle
    players.set(slot, p);
    hudReset(p);             // a slot that changed hands must not keep the last player's HUD classes
  }
  return p;
}
const crews = { [T]: [], [CT]: [] };
function resetCrews() {
  for (const team of [T, CT]) {
    crews[team] = [];
    for (let k = 0; k < CONFIG.CREWS; k++) crews[team].push({ a: -1, b: -1, loaded: false, loader: -1, loaderGen: 0, target: null, cooldown: 0, impacts: [], ai: undefined, spikedUntil: 0, gasAt: 0, gasLoaded: false, firedAt: -999 });
  }
}
resetCrews();
const shells = [];           // in flight
// counters: the per-minute perf line, the mock's coverage table and the balance report read them (globalThis.__twDebug)
const stats = { killsBy: {}, killsByTeam: {}, deploys: { infantry: 0, mortar: 0, air: 0 }, shots: 0, impacts: 0, assistShares: 0, bombs: 0, crashes: 0, unlocks: 0,
                heals: 0, upgrades: 0, swaps: 0, gunRefused: 0, roleSwaps: 0, swapRefused: 0, leash: 0, ladder: 0, uniforms: 0, nadesKept: 0, ambient: 0, deferred: 0, afk: 0, sanitised: 0, reloads: 0, blocked: 0,
                crewDeaths: 0, perfLines: 0, errors: 0, sightLocks: 0, loads: 0, planeHits: 0, teamLeft: 0, flights: 0, stows: 0, gunHits: 0, gunRounds: 0,
                // bots (85_ai): where infantry bots were sent, why the out-of-play leash moved one, the script-run roles and hand-overs
                botDeploys: { fire: 0, support: 0, area: 0 }, botLeash: { nml: 0, lobby: 0, far: 0, lock: 0, jam: 0 },
                aiPilots: 0, aiSorties: 0, aiGunRounds: 0, aiBombs: 0, aiCrews: 0, aiShots: 0, aiReleased: { humans: 0, yield: 0, trim: 0, lives: 0, lost: 0 },
                yields: { air: 0, seat: 0 },
                whistles: 0, rains: 0, weather: { night: 0, dawn: 0, dusk: 0 }, weatherSets: 0, flaresHeld: 0, gunFlashes: 0, dives: 0, divesSilent: 0,     // sounds started by the script (tw_whistle_attack, the tw_plane_dive_N pool)
                frontPoints: {}, raids: 0, roundEnds: { limit: 0, clock: 0 }, spikes: 0,   // 80_score: points by kind, raids begun, round ends, mortars spiked
                srvEvents: {}, shopWear: 0, shopStale: 0, shopRefused: 0, shopNo: 0,   // 35_server: reports by name; 36_shop: answers, late ones, refused, announced items not taken
                flares: 0, flaresRaid: 0, flareSounds: 0,            // 77_flares: star shells sent up, of them over raiders, launch pops played
                barrages: 0, pushes: 0,                              // 78_barrage: barrages fired, pushes blown
                roomIn: 0, strays: 0, disarmed: 0, roomBlocked: 0, cvarFix: 0,       // the briefing room: stays begun, men put back in, weapons taken, hits dropped; round settings set again
                spots: 0, spotKills: 0, aiSpotShots: 0, hudHeld: 0, hudRefused: 0, hudResets: 0, hudForced: 0, hudScrubs: 0, deployFails: 0, gasShells: 0, gasClouds: 0, gasHits: 0, gasKills: 0, gasSounds: 0, aiGas: 0 };            // 76_spot: men spotted, mortar kills on them, AI crew shots at them
try { globalThis.__twDebug = { players, crews, shells, stats, CONFIG }; } catch (e) {}
let poolIdx = 0;
