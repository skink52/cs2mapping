// ---------------------------------------------------------------- main loop and CS2 round flow

let rm = null;
const views = new Map();          // Arena -> ArenaView
let ready = false;
let lastTime = 0, acc = 0;
let phase = "lobby";              // lobby | running | ending
let startAt = 0;                  // game time when we may start the next Doom round
let lastPeopleScan = 0;
let nextPlaceCheck = 0;           // game time of the next check for people left standing in the lobby mid-round
const pendingKills = [];          // respawn modes: { at, victim, killer }
const allowDamage = new Set();
const specEdges = new Map();      // slot -> { next, prev, arena }
let realKillsBroken = false;
let respawnFailures = 0;          // in a row; three means CS2 isn't respawning and real kills stop until it does again
const lateRespawns = new Map();     // slot -> { at, pe }: killed by the script, still no new pawn after 8 s
const RESPAWN_LATE = 25;            // s until that counts as a failure (a wave of 10 s is only late)
const centerMsgs = new Map();     // arena -> { text, until }

function buildCfg() {
  const c = JSON.parse(JSON.stringify(DEFAULT_CFG));
  const Z = CONFIG.ZE;
  c.minPlayersToStart = CONFIG.MIN_PLAYERS;
  c.afkWarnTics = CONFIG.AFK_WARN * TICRATE; c.afkKickTics = CONFIG.AFK_KICK * TICRATE;
  c.staggerArenas = true;
  c.arena.altdeath = CONFIG.ITEMS_RESPAWN;
  c.arena.freelookAim = CONFIG.FREELOOK_AIM;
  c.arena.botSkill = CONFIG.BOT_SKILL;
  c.arena.zeKnockback = Z.KNOCKBACK;
  Object.assign(c.ze, {
    map: Z.MAP, capBase: Z.CAP_BASE, capPerPlayer: Z.CAP_PER_PLAYER, capMin: Z.CAP_MIN, capMax: Z.CAP_MAX, killDelayTics: Z.KILL_DELAY_TICS, drawWindowTics: Z.DRAW_WINDOW_TICS,
    zombieRespawnTics: Math.round(Z.ZOMBIE_RESPAWN * TICRATE), timeLimitTics: Z.TIME_LIMIT * TICRATE,
    aiBase: Z.AI_BASE, aiPerHuman: Z.AI_PER_HUMAN, classes: Z.CLASSES.slice(), holdScore: Z.HOLD_SCORE, escapeScore: Z.ESCAPE_SCORE,
    aiDamage: Z.AI_DAMAGE, zDamage: Z.ZOMBIE_DAMAGE, zHp: Z.ZOMBIE_HP, bossTakeover: Z.BOSS_TAKEOVER,
    surgeBase: Z.SURGE_BASE, surgePerHuman: Z.SURGE_PER_HUMAN, autoSurge: Z.AUTO_SURGE, farDist: Z.FAR_AI,
    dropChance: Z.DROP_CHANCE, dropTics: Math.round(Z.DROP_SECONDS * TICRATE), holdResupply: Object.assign({}, Z.HOLD_RESUPPLY),
    upgradeLadder: JSON.parse(JSON.stringify(Z.UPGRADE_LADDER)), ammoFloor: Z.AMMO_FLOOR,
  });
  const S = CONFIG.SURVIVAL;
  c.ze.survivalChance = S.CHANCE || 0;
  c.monsters = Object.assign({}, c.monsters, { waves: S.WAVES || 5, lives: S.LIVES !== undefined ? S.LIVES : 3, maxAlive: S.MAX_ALIVE || 36, difficulty: S.DIFFICULTY || 1 });
  c.bossTimeLimitTics = (S.SECONDS || 480) * TICRATE;
  c.finishGraceTics = 0;         // Survival: every arena has its full time, however early another one ends (escape rounds do not use it)
  c.arenaMax = 22;               // Survival: room for late joiners, 3 x 22 for 64 people; startSurvival sizes the arenas
  return c;
}

function cvars(list) { if (CONFIG.APPLY_CVARS) for (const c of list) Console.ServerCommand(c); }

// the map's own settings: at the start, once more 2 s later and at every round (a server's mode cfg may run after the map's start and undo them)
let cvarsAt = 0;
function mapCvars() { cvars(CONFIG.CVARS_ALWAYS); cvars(CONFIG.CVARS_ROUND); }

function init() {
  rm = new ZeRound(LEVELS, buildCfg());
  findPropTemplate();
  hud();
  scanPeople(true);
  mapCvars(); cvarsAt = Instance.GetGameTime() + 2;
  ready = true;
  lastTime = Instance.GetGameTime();
  startAt = lastTime + 1;
  hatHello();
  log(`v${VERSION} ready: ${rm.zeLevels().length} ZE levels (${LEVELS.length} placements), ${Object.keys(SPRITE_MODELS).length} sprite models, HUD ${hud() ? "on" : "MISSING"}, prop template ${findPropTemplate() ? "on" : "MISSING"}${statsOn ? ", server stats on (mgstat)" : ""}`);
}

function scanPeople(force) {
  const now = Instance.GetGameTime();
  if (!force && now - lastPeopleScan < 1) return;
  lastPeopleScan = now;
  const seen = new Set();
  for (const c of Instance.GetAllPlayerControllers()) {
    if (!c || !c.IsConnected()) continue;
    if (isGotv(c)) continue;   // the GOTV client is no player (10_util.js)
    const slot = c.GetPlayerSlot();
    seen.add(slot);
    const bot = c.IsBot();
    if (bot && !CONFIG.CS2_BOTS_PLAY) continue;
    if (!bot && !rm.person(slot)) clientSettings(slot);
    rm.addPerson(slot, c.GetPlayerName(), c.GetTeamNumber(), bot);
  }
  for (const slot of Array.from(rm.people.keys())) if (!seen.has(slot)) dropPerson(slot);
}

// client settings asked of each player once when they arrive (CS2 only accepts the ones a server may set; others
// are ignored with a console note on the player's side)
function clientSettings(slot) {
  for (const cmd of CONFIG.CLIENT_CVARS || []) guard("clientcvar", () => Console.ClientCommand(slot, cmd));
}

function dropPerson(slot) {
  hatForget(slot);
  statFlush(slot);   // before a newcomer can take the slot
  rm.removePerson(slot);
  parked.delete(slot);
  hudReset(slot);
  hudRelease(slot);
  specEdges.delete(slot);
  forgetKills(slot);
}

// someone left or changed team: their pending deaths are dropped, and kills they made go to the world
// (a newcomer can take the same slot within a second and must not get the credit)
function forgetKills(slot) {
  for (let i = pendingKills.length - 1; i >= 0; i--) {
    const k = pendingKills[i];
    if (k.victim === slot) { if (k.player) k.player.respawnGate = true; pendingKills.splice(i, 1); }
    else if (k.killer === slot) k.killer = null;
  }
}

// ---------------------------------------------------------------- round flow
function startDoomRound() {
  scanPeople(true);
  if (!rm.startRound()) {
    startAt = Instance.GetGameTime() + 5;
    if (!rm.zeLevels().length) warnOnce("nozelevels", "no ZE levels in the level data (records with a ze sidecar and side t/c)");
    return;
  }
  phase = "running"; hatHello();
  if (rm.survival) { startSurvivalRound(); return; }
  guard("music", () => musicStart("level", rm.base.id));
  cvars(["mp_ignore_round_win_conditions 1"]);
  // everyone respawns in CS2 after a scripted kill (a human comes back as a zombie, a zombie as a zombie); every kill
  // between players is across T and CT (a zombie keeps its CS2 team), so teammates are never enemies
  cvars(CONFIG.RESPAWN_CVARS_ON);
  cvars([rm.solo ? "mp_teammates_are_enemies 1" : "mp_teammates_are_enemies 0"]);      // (one side only: demon and human are of one CS2 team)
  // the CS2 round clock: at least ROUND_SECONDS, and a minute above this level's own limit (E1M4 780 s, MAP03 840 s)
  const zeSecs = rm.zeRoundSeconds();
  guard("roundtime", () => GameRules.SetRoundRemainingTime(Math.max(CONFIG.ROUND_SECONDS, zeSecs + 60) + CONFIG.ROUND_SLACK));
  pendingKills.length = 0;
  const n = { 2: 0, 3: 0 };
  for (const it of rm.plan) n[it.side] = it.grp.length;
  sayAll(`HELLMATCH ZE: ${rm.base.title} - T ${n[2]} vs CT ${n[3]}${rm.solo ? " (one side: survive the horde)" : ""}`);
  log(`round ${rm.roundNumber}: ze, ${rm.base.id} T ${n[2]} CT ${n[3]}${rm.solo ? " solo" : ""}`);
  roundHook(zeSecs, "escape");
}

// tell a server plugin how long this round can run (15 Dec 2026; SlimeMG MapRound.cs): "echo mground <seconds> <mode>". echo is on
// Valve's allow list for Workshop maps; without a plugin it only prints the line in the server console
function roundHook(seconds, mode) {
  if (CONFIG.ROUND_HOOK) guard("mground", () => Console.ServerCommand("echo mground " + Math.round(seconds) + " " + mode));
}

// a Survival round (co-op waves and a boss on the survival levels; MODES.boss in 75_ze.js)
function startSurvivalRound() {
  guard("music", () => musicStart("boss"));
  cvars(["mp_ignore_round_win_conditions 1"]);
  cvars(CONFIG.RESPAWN_CVARS_ON);
  cvars(["mp_teammates_are_enemies 0"]);
  guard("roundtime", () => GameRules.SetRoundRemainingTime(CONFIG.ROUND_SECONDS + CONFIG.ROUND_SLACK));
  pendingKills.length = 0;
  const desc = rm.plan.map((it) => `${it.L.title} (${it.grp.length})`).join(", ");
  sayAll(`HELLMATCH ZE: SURVIVAL - everyone together against the waves - ${desc}`);
  log(`round ${rm.roundNumber}: survival, arenas ${rm.plan.map((it) => it.L.id + ":" + it.grp.length).join(" ")}`);
  roundHook(rm.cfg.bossTimeLimitTics / TICRATE, "survival");
}

function onArenaBuilt(a) {
  views.set(a, new ArenaView(a));
  centerMsgs.set(a, { text: MODES[a.modeKey].name, until: Instance.GetGameTime() + 3 });
  for (const p of a.players.values()) {
    const pe = p.person;
    if (!pe || pe.bot && !CONFIG.CS2_BOTS_PLAY) continue;
    if (park(pe.slot) && p.mo) faceView(pe.slot, p.mo.angle);
  }
}

function endDoomRound() {
  if (phase !== "running") return;
  phase = "ending";
  guard("music", musicStop);
  statFlushAll();
  const r = rm.zeResult;
  sayAll("Round over - " + (r ? r.text : "no result"));
  cvars(["mp_ignore_round_win_conditions 0"]);
  const reason = r && r.winner === 2 ? CSRoundEndReason.TERRORISTS_WIN : r && r.winner === 3 ? CSRoundEndReason.CTS_WIN : CSRoundEndReason.DRAW;
  if (live(Entities.FindByName(CONFIG.MAP_PARAMS)[0])) {
    log(`FireWinCondition ${reason} (${r ? r.why + ": " + r.text : "no result"})`);
    guard("wincond", () => Entities.FireInput({ name: CONFIG.MAP_PARAMS, input: "FireWinCondition", value: reason }));
  } else {
    warnOnce("nomapparams", "no " + CONFIG.MAP_PARAMS + " entity: rounds end on the clock as draws");
    guard("endround", () => GameRules.SetRoundRemainingTime(1));
  }
}

function cleanupRound(entitiesGone) {
  guard("music", musicStop);
  for (const v of views.values()) {
    if (entitiesGone) { v.props.clear(); hatsClear(v, true); v.movers = []; v.anchors = null; }
    else { v.destroy(); if (v.anchors) v.anchors.release(); }
  }
  views.clear(); centerMsgs.clear();
  for (const slot of Array.from(parked.keys())) unpark(slot);
  if (entitiesGone) { freeProps.length = 0; propTemplate = undefined; hudCopiesValid = false; boothEnt = undefined; soundEnts.clear(); }
  rm.endRoundCleanup();
  rm.state = "idle";
  pendingKills.length = 0;
  phase = "lobby";
}

// ---------------------------------------------------------------- CS2 kills
function csKill(victimSlot, killerSlot) {
  const vp = pawnOf(victimSlot);
  if (!vp || !vp.IsAlive()) return false;
  // killer null = the killer left (world kill); killer = victim = Doom suicide
  let attacker = killerSlot === null ? undefined : killerSlot !== undefined && killerSlot !== victimSlot ? pawnOf(killerSlot) : vp;
  if (attacker && !attacker.IsAlive()) attacker = controllerOf(killerSlot) || undefined;
  allowDamage.add(victimSlot);
  guard("cskill", () => vp.TakeDamage({
    damage: 1000, attacker, inflictor: attacker,
    damageTypes: CSDamageTypes.BULLET, damageFlags: CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR,
  }));
  allowDamage.delete(victimSlot);
  const died = !live(vp) || !vp.IsAlive();
  const vc = controllerOf(victimSlot), kc = killerSlot != null && killerSlot !== victimSlot ? controllerOf(killerSlot) : undefined;
  if ((vc && !vc.IsBot()) || (kc && !kc.IsBot())) guard("killlog", () => log(`CS2 kill: ${kc ? kc.GetPlayerName() + " (team " + kc.GetTeamNumber() + ", score " + kc.GetScore() + ")" : "self/world"} -> ${vc ? vc.GetPlayerName() + " (team " + vc.GetTeamNumber() + ")" : victimSlot}${died ? "" : " BLOCKED"}`));
  if (!died) warnOnce("killblocked", "a scripted CS2 kill was blocked (plugin or damage settings?) - frags still count in the arena");
  return died;
}

// a monster kill on the CS2 scoreboard: score points with AddScore (a script can't touch the kills column or rank
// plugins; SERVER_STATS hands monster kills to a server plugin that can)
function monsterScore(arena, e) {
  const slot = e.killer.slot;
  const pts = e.boss ? CONFIG.MONSTER_SCORE_BOSS : CONFIG.MONSTER_SCORE;
  if (pts && !GameRules.IsWarmupPeriod()) {
    const c = controllerOf(slot);
    if (c) guard("monsterscore", () => c.AddScore(pts));
  }
}

// ---------------------------------------------------------------- stats for a server plugin (CONFIG.SERVER_STATS)
// "mgstat <slot> <stat> [n]": the plugin adds n (default 1) to that player's count for the server's current mode
// (best_* stats: the plugin keeps the highest n). Names (docs/SERVER_STATS_NOTE.md):
//   pve_kills            AI monsters killed (boss_kills: a stage boss, also a pve kill)
//   ze_escapes           a live human in the escape zone when the escape completed
//   ze_survivor_wins     a live human on the winning side when the round ended
//   ze_holds             a live human when a timed hold completed
//   ze_infections        as a zombie player, killed a human (ze_boss_player_kills: while driving a boss, also an infection)
//   ze_zombie_kills      as a human, killed a zombie player
//   ze_boss_takeovers    took control of a stage boss
//   ze_finale_wins       reached the escape finale and the side won the round (alive or not)
//   best_ze_stage n      the furthest stage reached as a live human this round
// Everything is added up per player and sent once a second at most (SERVER_STATS_EVERY), before the player's slot is
// freed and at the end of the round; best_ze_stage keeps its highest n. Humans only: never bots, never in warmup.
// PvP kills and deaths are real CS2 kills, so the plugin gets those from game events. Each goes out as "echo mgstat ...": a
// dedicated server drops any command a Workshop map sends that isn't on Valve's allow list, and echo is on it (the plugin reads echo lines).
let statsOn = !!CONFIG.SERVER_STATS;
const statPending = new Map();   // slot -> { <stat>: n } (best_* stats: the highest n)
const STAT_ORDER = ["pve_kills", "boss_kills", "ze_zombie_kills", "ze_infections", "ze_boss_player_kills", "ze_boss_takeovers", "ze_holds", "ze_escapes", "ze_survivor_wins", "ze_finale_wins", "best_ze_stage"];
let statNext = 0;
function statSend(slot, stat, n, always) {
  const cmd = "echo mgstat " + Math.floor(slot) + " " + String(stat).replace(/[^a-z0-9_]/gi, "") + (n > 1 || always ? " " + Math.floor(n) : "");
  guard("mgstat", () => Console.ServerCommand(cmd));
}
function statHuman(slot) {
  if (!statsOn || slot === undefined || slot === null || slot < 0 || GameRules.IsWarmupPeriod()) return false;
  const c = controllerOf(slot);
  return !!c && !c.IsBot();
}
// add n to a player's stat (best_*: keep the highest n), sent with the next flush
function statAdd(slot, stat, n) {
  if (!statHuman(slot)) return;
  let s = statPending.get(slot);
  if (!s) { s = {}; statPending.set(slot, s); }
  if (stat.startsWith("best_")) s[stat] = Math.max(s[stat] || 0, n);
  else s[stat] = (s[stat] || 0) + (n === undefined ? 1 : n);
}
function statMonster(slot, boss) {
  statAdd(slot, "pve_kills");
  if (boss) statAdd(slot, "boss_kills");
}
function statPlayers(list, stat, n) { for (const p of list || []) if (p && !p.isBot) statAdd(p.slot, stat, n); }
function statFlush(slot) {
  const s = statPending.get(slot);
  if (!s) return;
  statPending.delete(slot);
  for (const k of STAT_ORDER) if (s[k]) statSend(slot, k, s[k], k.startsWith("best_"));
  for (const k of Object.keys(s)) if (!STAT_ORDER.includes(k) && s[k]) statSend(slot, k, s[k], k.startsWith("best_"));
}
function statFlushAll() { for (const slot of Array.from(statPending.keys())) statFlush(slot); }
function statTick(now) {
  if (!statPending.size || now < statNext) return;
  statNext = now + (CONFIG.SERVER_STATS_EVERY || 1);
  statFlushAll();
}
function statsSwitch(on) {
  if (statsOn === on) return;
  if (!on) statFlushAll();
  statsOn = on;
  log(`server stats ${on ? "on" : "off"} (mgstat commands for a stats plugin)`);
}

// ZE kill credit (ZE_DESIGN.md 1.6): a human killed by a zombie player -> that player's CS2 kill (always across T/CT);
// by an AI zombie, the level or a teammate's telefrag -> a world kill. A zombie player killed by a human -> the human's
// kill; by the world -> a world kill. Every death is a CS2 kill after KILL_DELAY; CS2 then respawns the pawn, which
// opens the gate for the next Doom body (the human's zombie, or the zombie's next one).
function onDoomKill(arena, e) {
  const v = e.victim, k = e.killer;
  for (const p of [v, k]) if (p) { p.message = e.text; p.messageTime = arena.leveltime; }
  if (CONFIG.REAL_KILLS && GameRules.IsWarmupPeriod()) warnOnce("warmupkills", "warmup: kills are not sent to the CS2 scoreboard until warmup ends");
  // only zombie <-> human kills; in the finale (Round 4) T <-> CT kills between humans
  const across = !!k && k !== v && e.kind !== "monster" && (arena.zeFinale ? !!k.person && !!v.person && k.person.zeSide !== v.person.zeSide : !!k.zclass !== !!v.zclass);
  if (!CONFIG.REAL_KILLS || realKillsBroken || GameRules.IsWarmupPeriod()) {
    if (CONFIG.ADD_SCORE && across) { const c = controllerOf(k.slot); if (c) guard("addscore", () => c.AddScore(1)); }
    return;
  }
  const credited = across;
  v.respawnGate = false;
  pendingKills.push({ at: Instance.GetGameTime() + CONFIG.KILL_DELAY, victim: v.slot, killer: credited ? k.slot : null, player: v, since: Instance.GetGameTime() });
}

// the Doom player that a pending kill belongs to now (a dead human has become a zombie in the other arena meanwhile)
function killOwner(k) {
  const pe = rm.person(k.victim);
  if (pe && k.player.zeFinaleDeath) return k.player;   // a finale death: the player may be watching by now, the kill still goes out
  if (!pe || !pe.player) return null;
  if (pe.player === k.player) return pe.player;
  return k.player.zclass ? null : (pe.zeRole === "zombie" && pe.player.zclass ? pe.player : null);
}

// CS2 gave a killed player a new pawn, however late: it does respawn, so the kills go on (27 Dec 2026: three late ones used to switch them off for the rest of the map)
function respawnSeen(slot) {
  respawnFailures = 0;
  const w = lateRespawns.get(slot); lateRespawns.delete(slot);
  if (w) { const s = Instance.GetGameTime() - w.at; if (s > 8) warnOnce("laterespawn", `CS2 took ${s.toFixed(0)} s to respawn ${w.pe.name} after a scripted kill - check mp_respawnwavetime_t/ct`); }
  if (realKillsBroken) { realKillsBroken = false; log("CS2 respawns players again: real kills are on again"); }
}
function lateRespawnCheck(now) {
  for (const [slot, w] of lateRespawns) {
    const c = controllerOf(slot);
    if (rm.person(slot) !== w.pe || !c || !c.IsConnected() || w.pe.csTeam < 2) { lateRespawns.delete(slot); continue; }
    const pawn = pawnOf(slot);
    if (pawn && guard("alive", () => pawn.IsAlive())) { respawnSeen(slot); continue; }      // (the spawn event was missed)
    if (w.counted || now - w.at < RESPAWN_LATE) continue;
    w.counted = true; respawnFailures++;
    log(`CS2 did not respawn ${w.pe.name} within ${RESPAWN_LATE} s after a scripted kill (${respawnFailures} in a row)`);
    if (respawnFailures >= 3 && !realKillsBroken) { realKillsBroken = true; log("CS2 is not respawning killed players - check mp_respawn_on_death_t/ct. Real kills stop until it does, or until the next round."); }
  }
}

function processKills(now) {
  if (lateRespawns.size) lateRespawnCheck(now);
  for (let i = pendingKills.length - 1; i >= 0; i--) {
    const k = pendingKills[i];
    if (k.done) {
      // waiting for CS2 to respawn the pawn
      if (now - k.at > 8) {
        const owner = killOwner(k);
        if (owner) owner.respawnGate = true;
        k.player.respawnGate = true;
        pendingKills.splice(i, 1);
        const pe = rm.person(k.victim), c = controllerOf(k.victim);
        const still = owner && pe && pe.status === "playing" && pe.arena && !pe.arena.finished && c && c.IsConnected();
        if (!still) continue;
        lateRespawns.set(k.victim, { at: k.at, pe });
      }
      continue;
    }
    if (now < k.at) continue;
    const owner = killOwner(k);
    if (!owner) { k.player.respawnGate = true; pendingKills.splice(i, 1); continue; }
    if (csKill(k.victim, k.killer)) { k.done = true; parked.delete(k.victim); }
    else { owner.respawnGate = true; k.player.respawnGate = true; pendingKills.splice(i, 1); }
  }
}

// ---------------------------------------------------------------- events from the playsim
// kills between players: a zombie player's human kill (an infection; also a boss player kill while driving a boss), a
// human's zombie player kill
function zeKillStats(e) {
  const k = e.killer, v = e.victim;
  if (!k || !v || k === v || !statsOn) return;
  if (k.zclass && !v.zclass) {
    statAdd(k.slot, "ze_infections");
    if (ZCLASS[k.zclass] && ZCLASS[k.zclass].boss) statAdd(k.slot, "ze_boss_player_kills");
  } else if (!k.zclass && v.zclass) statAdd(k.slot, "ze_zombie_kills");
}

// a line for a human's bottom HUD line ("UPGRADE: CHAINGUN + SSG", "RESUPPLY"): queued, each shown for 3 s in turn
function zeNote(p, text) {
  const pe = p && p.person;
  if (!pe || pe.bot) return;
  const q = pe.zeNotes || (pe.zeNotes = []);
  if (q.length < 4) q.push({ text, until: 0 });
}
function zeNoteNow(pe, now) {
  const q = pe.zeNotes;
  if (!q || !q.length) return "";
  while (q.length && q[0].until && now >= q[0].until) q.shift();
  if (!q.length) return "";
  if (!q[0].until) q[0].until = now + 3;
  return q[0].text;
}

function handleArenaEvents(a) {
  const view = views.get(a);
  for (const e of a.events) {
    switch (e.type) {
      case "sound": if (view) playSound(view, e); break;
      case "localsound": if (view && e.player.mo) playSound(view, { sfx: e.sfx, mo: e.player.mo, x: e.player.mo.x, y: e.player.mo.y, z: e.player.mo.z + 40 }); break;
      case "msg": e.player.message = e.text; e.player.messageTime = a.leveltime; break;
      case "kill": onDoomKill(a, e); zeKillStats(e); break;
      case "teleport": case "spawn": faceView(e.player.slot, e.angle); break;
      case "fight": centerMsgs.set(a, { text: "FIGHT!", until: Instance.GetGameTime() + 1.2 }); break;
      // zombie escape: stages, messages, the boss, score
      case "zeStage":
        if (e.phase === "start") centerMsgs.set(a, { text: e.name, until: Instance.GetGameTime() + 3 });
        else if (!e.escape) centerMsgs.set(a, { text: "STAGE CLEAR", until: Instance.GetGameTime() + 2 });
        log(`${a.mapId}: stage ${e.phase} ${e.name}${e.escape ? " (escaped " + e.escaped + ")" : ""}`);
        break;
      case "zeMsg":
        for (const p of a.players.values()) if (!p.zclass) { p.message = e.text; p.messageTime = a.leveltime; }
        break;
      case "zeBoss":
        centerMsgs.set(a, { text: "BOSS INCOMING", until: Instance.GetGameTime() + 4 });
        sayAll(`${ZE_SIDE_NAME[a.zeSide]}: the guardian is here - ${e.name.toLowerCase()}`);
        guard("music", () => musicBoss());
        break;
      case "zeMusic": guard("music", () => (e.id === "boss" ? musicBoss() : musicStart(e.id || "level", rm.base && rm.base.id))); break;
      // player bosses: the offer (zombie players see "PRESS E TO BECOME THE BOSS" while a.ze.offer is up), the takeover, the AI taking it back
      case "zeBossOptIn":
        e.player.message = "BOSS REQUESTED - MOST HUMAN KILLS WINS"; e.player.messageTime = a.leveltime;
        break;
      case "zeBossTaken": {
        const pe = e.player.person;
        statAdd(e.player.slot, "ze_boss_takeovers");
        if (pe) pe.zeBossUntil = Instance.GetGameTime() + 5;
        centerMsgs.set(a, { text: "THE BOSS IS A PLAYER!", until: Instance.GetGameTime() + 3 });
        sayAll(`${ZE_SIDE_NAME[a.zeSide]}: ${e.player.name} is the ${e.name.toLowerCase()}`);
        log(`${a.mapId}: ${e.player.name} took over the boss (${e.why})`);
        break;
      }
      case "zeBossBack":
        if (e.player) { e.player.message = "THE AI TOOK THE BOSS BACK"; e.player.messageTime = a.leveltime; }
        if (e.player && e.player.person) e.player.person.zeBossUntil = 0;
        log(`${a.mapId}: the AI took the boss back from ${e.player ? e.player.name : "?"} (${e.why})`);
        break;
      // Round 3: ammo and upgrades (a line at the bottom of each human's screen), surges, stats
      case "zeGive": for (const p of e.players) zeNote(p, "UPGRADE: " + e.weapons.join(" + ").toUpperCase()); break;
      case "zeResupply": for (const p of e.players) zeNote(p, "RESUPPLY"); break;
      case "zeSurge": centerMsgs.set(a, { text: "HERE THEY COME", until: Instance.GetGameTime() + 2.5 }); break;
      // Survival rounds
      case "wave": centerMsgs.set(a, { text: `WAVE ${e.wave} OF ${e.of}`, until: Instance.GetGameTime() + 3 }); break;
      case "waveCleared": centerMsgs.set(a, { text: "WAVE CLEARED", until: Instance.GetGameTime() + 3 }); break;
      case "bossWave":
        centerMsgs.set(a, { text: "BOSS INCOMING", until: Instance.GetGameTime() + 4 });
        sayAll(`${a.mapTitle}: the boss is here - ${String(e.name).toLowerCase()}`);
        break;
      case "bossDown": centerMsgs.set(a, { text: e.noBoss ? "WAVE CLEARED" : "BOSS DOWN!", until: Instance.GetGameTime() + 3 }); break;
      case "zeHold": statPlayers(e.players, "ze_holds"); break;
      case "zeEscaped": statPlayers(e.players, "ze_escapes"); break;
      case "zeReach": statPlayers(e.players, "best_ze_stage", e.stage); break;
      case "zeScore":
        if (!GameRules.IsWarmupPeriod()) for (const p of e.players) { const c = controllerOf(p.slot); if (c && e.points) guard("zescore", () => c.AddScore(e.points)); }
        break;
      case "monsterKill":
        if (e.boss && e.killer) { e.killer.message = `YOU KILLED THE ${String(e.name).toUpperCase()}`; e.killer.messageTime = a.leveltime; }
        if (e.killer) { monsterScore(a, e); statMonster(e.killer.slot, e.boss); }
        break;
    }
  }
  a.events.length = 0;
}

function handleRoundEvents() {
  for (const e of rm.events) {
    switch (e.type) {
      case "arenaEnd":
        centerMsgs.set(e.arena, { text: hudResult(e.result), until: Instance.GetGameTime() + 4 });
        if (!e.again) sayAll(`${e.arena.mapTitle}: ${e.result.text}`);
        break;
      case "afkWarn":
        if (e.person.player) { e.person.player.message = "MOVE OR YOU WILL BE MARKED AFK"; e.person.player.messageTime = e.person.arena ? e.person.arena.leveltime : 0; }
        break;
      case "grace":
        for (const a of rm.arenas) if (!a.finished) centerMsgs.set(a, { text: `${Math.round(e.tics / TICRATE)} SECONDS LEFT`, until: Instance.GetGameTime() + 3 });
        break;
      case "arenaBuilt":
        onArenaBuilt(e.arena);
        break;
      case "replaced":
        forgetKills(e.bot.slot);
        log(`${e.person.name} took ${e.bot.name}'s place in ${e.arena.mapTitle}`);
        break;
      case "roundOver":
        endDoomRound();
        break;
      case "zeSwap":
        // the camera keeps looking at the corpse until the zombie body appears; the HUD says what happened
        if (e.person.player) { e.person.player.message = "YOU DIED - YOU RISE AS A ZOMBIE"; e.person.player.messageTime = e.to.leveltime; }
        dlog(`${e.person.name}: human of ${ZE_SIDE_NAME[e.person.zeSide]} -> zombie in ${e.to.mapId}`);
        break;
      case "zeEnd": statPlayers(e.survivors, "ze_survivor_wins"); statPlayers(e.finaleWinners, "ze_finale_wins"); break;
      // the escape finale (Round 4): the message in the centre for everyone (as one image when the HUD build has it;
      // else a short centre line and the whole sentence on everyone's message line)
      case "zeFinale": {
        const img = typeof HUD_STRING_INDEX !== "undefined" && HUD_STRING_INDEX.has(e.text);
        const until = Instance.GetGameTime() + 5;
        for (const a of rm.arenas) {
          centerMsgs.set(a, { text: img ? e.text : e.short, until });
          if (!img) for (const p of a.players.values()) { p.message = e.text; p.messageTime = a.leveltime; }
        }
        sayAll(e.text);
        log(`finale: ${e.text} (${e.arena.mapId})`);
        break;
      }
      case "zeFinaleOut":
        if (e.person) dlog(`${e.person.name}: killed in the finale - watching`);
        break;
      case "zeZombie":
        if (e.first && e.person) e.person.zeBannerUntil = Instance.GetGameTime() + 4;
        if (e.person) e.person.zeClassUntil = Instance.GetGameTime() + 2.5;
        break;
    }
  }
  rm.events.length = 0;
}

// ---------------------------------------------------------------- per-tick work
// the arena's own lines (mode and clock, score, centre message) are the same for everyone looking at that arena:
// worked out once per arena per server tick
let thinkSerial = 0;
const arenaLinesMemo = new WeakMap();   // Arena -> { serial, line1, line2, center }
function zeClock(sec) { sec = Math.max(0, sec); return Math.floor(sec / 60) + ":" + String(sec % 60).padStart(2, "0"); }
// a text bar for the HUD font: [=====-----] (width cells)
const ZE_BAR = 20;
function zeBar(frac) { const n = Math.max(0, Math.min(ZE_BAR, Math.round(frac * ZE_BAR))); return "[" + "=".repeat(n) + "-".repeat(ZE_BAR - n) + "]"; }

function arenaLines(a, now) {
  let m = arenaLinesMemo.get(a);
  if (m && m.serial === thinkSerial) return m;
  const ze = a.ze;
  let line1 = "", line2 = "", bar = "";
  if (ze) {
    const st = ze.stageInfo();
    line1 = st.name + (st.frac >= 0 && st.left > 0 ? " " + st.left + "S" : "");
    const left = Math.ceil((ze.timeLimitTics - Math.max(0, a.time - rm.cfg.countdownTics)) / TICRATE);
    line2 = (rm.solo ? `${ZE_SIDE_NAME[a.zeSide]} ${rm.humansAlive(a.zeSide)} ALIVE` : `T ${rm.humansAlive(2)} ALIVE  CT ${rm.humansAlive(3)} ALIVE`) + "  " + zeClock(left);
    if (st.boss) bar = (st.boss.name.length > 14 ? "BOSS" : st.boss.name) + " " + zeBar(st.boss.frac);
    else if (st.frac >= 0) bar = st.holding ? (st.escape ? "ESCAPE " : "HOLD ") + zeBar(st.frac) : "ZONE EMPTY - TIMER PAUSED";
  } else if (a.coop && a.director) {
    // a Survival arena: the wave and the clock, what is left to kill (the viewer's lives are added in infoFor)
    const d = a.director;
    const left = Math.ceil((rm.cfg.bossTimeLimitTics - a.time) / TICRATE);
    line1 = (d.wave >= d.cfg.waves ? "BOSS" : d.wave > 0 ? `WAVE ${d.wave} OF ${d.cfg.waves}` : "SURVIVAL") + " - " + zeClock(left);
    line2 = d.wave >= d.cfg.waves ? `${d.left()} TO KILL` : `${d.left()} MONSTERS`;
  } else if (a.zeFinale && rm.finale) {
    // the escape finale: who is in, both sides' live humans (the finale and their own arenas), the round's clock
    const F = rm.finale;
    line1 = F.fight ? "FINAL FIGHT" : "ESCAPED";
    line2 = `T ${rm.humansAlive(2)} ALIVE  CT ${rm.humansAlive(3)} ALIVE  ` + zeClock(Math.ceil(rm.zeTimeLeftTics() / TICRATE));
    bar = F.fight ? "LAST SIDE STANDING WINS" : "ESCAPED - THEY MAY FOLLOW";
  }
  let center = "";
  const cm = centerMsgs.get(a);
  if (a.countdown > 0) center = String(Math.ceil(a.countdown / TICRATE));
  else if (cm && now < cm.until) center = cm.text;
  else if (a.finished && a.result) center = hudResult(a.result);
  if (!m) { m = { serial: 0, line1: "", line2: "", center: "", bar: "" }; arenaLinesMemo.set(a, m); }
  m.serial = thinkSerial; m.line1 = line1; m.line2 = line2; m.center = center; m.bar = bar;
  return m;
}

// the rising line per class (fixed text, so tools/hud_strings.py draws each as one picture); an unknown class gets the plain one
const ZE_RISING_AS = { IMP: "RISING AS AN IMP", DEMON: "RISING AS A DEMON", LOSTSOUL: "RISING AS A LOST SOUL" };

function infoFor(pe, now) {
  const spectating = pe.status === "spectating" && pe.spec;
  // a spectator sees the arena they are watching (after E / jump that can be another one than their own)
  const a = (spectating && rm.arenas[pe.spec.arena]) || pe.arena;
  if (!a) return { line1: "", line2: "", center: "", spec: "", spec2: "" };
  const al = arenaLines(a, now);
  const center = al.center;
  let line1 = al.line1;
  let line2 = al.line2;
  // bottom line (spec) and the line above it (spec2): the stage / boss bar, a zombie's class and ability, spectators
  let spec = "", spec2 = al.bar, msg = "";
  const me = !spectating && pe.player && pe.player.arena === a ? pe.player : null;
  if (spectating) {
    const t = a.players.get(pe.spec.target);
    spec2 = t ? "SPECTATING " + hudName(t.name) : "SPECTATING";
    if (pe.afk) spec = awayText(pe);
    else if (pe.csTeam !== 2 && pe.csTeam !== 3) spec = "JOIN T OR CT TO PLAY";
    else spec = rm.canJoin(pe) ? "TYPE !BACK TO PLAY" : "YOU PLAY NEXT ROUND";
  } else if (pe.afk) spec = awayText(pe);
  else if (me && me.zclass) {
    const c = ZCLASS[me.zclass];
    const rising = me.playerstate !== "live" || !me.mo;
    const offer = a.ze && a.ze.offer && a.ze.bossEligible(me);
    const recent = me.message && a.leveltime - me.messageTime < 4 * TICRATE;   // who killed them stays readable
    // while dead / rising: the class of the next body (random each life, chosen by the core)
    if (rising) { spec = ZE_RISING_AS[c.key] || "RISING AS A ZOMBIE"; if (!recent) msg = "RISING AS A ZOMBIE..."; }
    else spec = c.name + "  " + c.ability + (me.zcd > 0 ? " " + (me.zcd / TICRATE).toFixed(1) + "S" : " READY");
    if (pe.zeBannerUntil > now) msg = "YOU ARE A ZOMBIE - HUNT THE " + ZE_SIDE_NAME[a.zeSide] + " HUMANS";
    else if (pe.zeClassUntil > now && !rising && !c.boss) msg = "YOU ARE " + (c.key === "IMP" ? "AN " : "A ") + c.name + " - MOUSE2 / R: " + c.ability;
    if (c.boss && pe.zeBossUntil > now) msg = c.melee ? "YOU ARE THE BOSS - MOUSE1 " + c.atkName + "  MOUSE2/R " + c.ability : "YOU ARE THE BOSS - MOUSE1/MOUSE2/R: " + c.ability;
    // a new boss is up for takeover: the first E near a zombie spawn takes it, else most human kills among who asked
    if (offer && !a.ze.offer.opted.has(me)) msg = "PRESS E TO BECOME THE BOSS";
  } else if (me && a.coop) {
    if (me.lives !== undefined) line2 += `  LIVES ${Math.max(0, me.lives)}`;
    if (a.countdown > 0) spec = "SURVIVAL: EVERYONE AGAINST THE WAVES";
    else if (me.playerstate === "dead") spec = me.lives !== undefined && me.lives <= 0 ? "OUT OF LIVES" : "RESPAWNING...";
    else spec = zeNoteNow(pe, now);
  } else if (me && a.countdown > 0) spec = "HUMANS: HOLD THE ZONES, ESCAPE";
  else if (me) spec = zeNoteNow(pe, now);
  // !help: controls on the message line and chat commands at the bottom, over whatever was there
  if (pe.helpUntil > now) {
    msg = me && me.zclass ? "MOUSE1 ATTACK  MOUSE2/R ABILITY  E USE" : "R NEXT  F PREV  E USE  SHIFT WALK";
    spec = "CHAT: !WATCH  !BACK  !HUD";
    line2 = "MUSIC: MAIN MENU MUSIC SLIDER";
    if (hatServer) line1 = HAT_HELP;
    if (spectating) spec2 = "MOUSE1/2 SWITCH PLAYER" + (rm.arenas.length > 1 ? "  E NEXT ARENA" : "");
  }
  return { line1, line2, center, spec, spec2, msg, sbar: pe.hudPos, text: pe.textSize };
}

// who stepped out by !watch is no idle player: the line says so (skink52, 27 Dec 2026). pe.watching: set by !watch, taken back by !back, by choosing a side and when the idle check marks him (70_round)
function awayText(pe) { return (pe.watching ? "WATCHING" : "AFK") + " - TYPE !BACK TO PLAY"; }
let lobbyNext = 0, lobbyCycle = 0, lobbyWaiting = 0;   // lobbyCycle: which arena the lobby status shows (changes every 3 s)
function lobbyInfo(pe, now) {
  const info = { line1: "", line2: "", center: "", spec: "", text: pe.textSize };
  if (phase === "running") {
    const rem = guard("remaining", () => GameRules.GetRoundRemainingTime());
    const left = rem === undefined ? 0 : Math.max(0, Math.ceil(rem - CONFIG.ROUND_SLACK));
    info.line1 = `ROUND ${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")} LEFT`;
    if (rm.survival) info.line2 = "SURVIVAL";
    else if (rm.base) info.line2 = (rm.solo ? rm.base.title : `${rm.base.title}: T ${rm.humansAlive(2)} CT ${rm.humansAlive(3)}`).slice(0, 32);
    if (pe.afk) info.spec = awayText(pe);
    else if (pe.csTeam !== 2 && pe.csTeam !== 3) info.spec = "JOIN T OR CT TO PLAY";
    else info.spec = rm.canJoin(pe) ? "JOINING..." : "YOU PLAY NEXT ROUND";
  } else if (phase === "ending") {
    info.line1 = "ROUND OVER";
    info.center = "NEXT ROUND SOON";
  } else {
    const need = CONFIG.MIN_PLAYERS - lobbyWaiting;
    if (need > 0) {
      info.line1 = `WAITING FOR PLAYERS ${lobbyWaiting}/${CONFIG.MIN_PLAYERS}`;
      info.line2 = `NEED ${need} MORE ON T OR CT`;
    } else {
      const t = Math.max(0, Math.ceil(startAt - now));
      info.line1 = GameRules.IsFreezePeriod() ? "ROUND STARTS AFTER FREEZE TIME" : t > 0 ? `ROUND STARTS IN ${t}` : "ROUND STARTING...";
    }
    if (pe.afk) info.spec = awayText(pe);
    else if (pe.csTeam !== 2 && pe.csTeam !== 3) info.spec = "JOIN T OR CT TO PLAY";
  }
  if (pe.helpUntil > now) { info.center = "R NEXT  F PREV  E USE"; info.spec = "SHIFT WALK  !WATCH !BACK !HUD"; info.line2 = "MUSIC: MAIN MENU MUSIC SLIDER"; if (hatServer) info.line1 = HAT_HELP; }
  return info;
}

function lobbyHud(now) {
  if (now < lobbyNext) return;
  lobbyNext = now + 0.25;
  lobbyCycle = Math.floor(now / 3);
  lobbyWaiting = 0;
  for (const pe of rm.people.values()) if ((pe.csTeam === 2 || pe.csTeam === 3) && !(pe.afk && !pe.bot)) lobbyWaiting++;
  // when the HUD changes per tick run out (everyone redrawn after a restart, a busy ballot) the next pass carries on
  // next tick from where this one stopped, so the people late in the list aren't left with a blank screen
  const list = lobbyList; list.length = 0;
  for (const pe of rm.people.values()) list.push(pe);
  const n = list.length;
  for (let i = 0; i < n; i++) {
    const k = (lobbyResume + i) % n;
    const pe = list[k];
    if (pe.bot || parked.has(pe.slot)) continue;
    if (phase === "running" && pe.status !== "none") continue;
    if (hudBudget <= 0) { lobbyResume = k; lobbyNext = now; list.length = 0; return; }
    guard("lobbyhud", () => hudLobby(pe.slot, lobbyInfo(pe, now)));
  }
  lobbyResume = 0;
  list.length = 0;
}
const lobbyList = [];
let lobbyResume = 0;

function spectatorInput(pe, pk) {
  const pawn = pk.pawn;   // checked by the caller this tick
  let ed = specEdges.get(pe.slot);
  if (!ed) { ed = { next: false, prev: false, arena: false }; specEdges.set(pe.slot, ed); }
  if (pawn.WasInputJustPressed(CSInputs.ATTACK)) ed.next = true;
  if (pawn.WasInputJustPressed(CSInputs.ATTACK2)) ed.prev = true;
  if (pawn.WasInputJustPressed(CSInputs.USE) || pawn.WasInputJustPressed(CSInputs.JUMP)) ed.arena = true;
  if (ed.next) { rm.fixSpectate(pe, 1); ed.next = false; }
  if (ed.prev) { rm.fixSpectate(pe, -1); ed.prev = false; }
  if (ed.arena) { rm.fixSpectate(pe, "arena"); ed.arena = false; }
  const ang = pawn.GetEyeAngles();
  if (Math.abs(angleDiff(pk.lastYaw, ang.yaw)) > 2) rm.markActive(pe.slot);
  pk.lastYaw = normAngle(ang.yaw);
}

const viewList = [];
let viewFrom = 0;       // who is drawn first
function frame(dt, now) {
  soundsThisTick = 0;
  spawnBudget = CONFIG.SPAWN_BUDGET;
  scanPeople(false);
  lobbyHud(now);
  if (phase === "lobby") {
    if (now >= startAt && !GameRules.IsFreezePeriod()) startDoomRound();
    return;
  }
  if (phase !== "running") return;
  // safety net: anyone on T/CT standing in the lobby with a live pawn goes in (or watches) within a second
  if (now >= nextPlaceCheck) {
    nextPlaceCheck = now + 1;
    for (const pe of rm.people.values()) if (pe.status === "none") placeLateJoiner(pe, true);
  }
  // input for everyone in an arena. Button edges (weapon switch, spectator keys) are read every server tick so short
  // presses are never missed; held buttons, movement and view angles only on ticks where a Doom tic runs (what a
  // tic sees is the last sample before it, so the in-between reads changed nothing)
  const ticDue = acc + dt >= 1 / TICRATE;
  for (const pe of rm.people.values()) {
    if (pe.status === "playing" && pe.player && !pe.player.isBot) {
      let pk = parked.get(pe.slot);
      if (!pk || !live(pk.pawn)) pk = pe.player.respawnGate === false ? undefined : park(pe.slot);
      if (pk && sampleInput(pe.slot, pe.player, pk, ticDue, now)) rm.markActive(pe.slot);
      if (pk) applyEdges(pe.player, pk);
    } else if (pe.status === "spectating") {
      let pk = parked.get(pe.slot);
      if (!pk || !live(pk.pawn)) pk = park(pe.slot);
      if (pk) spectatorInput(pe, pk);
    } else if (pe.bot && pe.status === "playing") {
      if (!parked.has(pe.slot) && pe.player.respawnGate !== false) park(pe.slot);
    }
  }
  // Doom tics at 35 Hz
  acc += dt;
  let ran = 0;
  const remaining = guard("remaining", () => GameRules.GetRoundRemainingTime());
  while (acc >= 1 / TICRATE && ran < 4) {
    acc -= 1 / TICRATE; ran++;
    rm.tic(remaining === undefined ? undefined : remaining - CONFIG.ROUND_SLACK);
    for (const a of rm.arenas) handleArenaEvents(a);
    handleRoundEvents();
    if (phase !== "running") return;
  }
  if (acc > 4 / TICRATE) acc = 0;
  const alpha = CONFIG.TICK_INTERP ? Math.min(1, acc * TICRATE) : 1;
  processKills(now);
  // world
  // who looks at each arena (players in it, spectators watching it): things far from all of them aren't drawn
  if (selfHide && ran) viewerTags.clear();
  for (const v of views.values()) v.viewers.length = 0;
  for (const pe of rm.people.values()) {
    if (pe.bot || !parked.has(pe.slot)) continue;
    let a = null, t = null;
    if (pe.status === "playing" && pe.arena && pe.player) { a = pe.arena; t = pe.player; }
    else if (pe.status === "spectating" && pe.spec) { a = rm.arenas[pe.spec.arena]; t = a && a.players.get(pe.spec.target); }
    const v = a && views.get(a);
    if (v && t && t.mo) v.viewers.push(t.mo);
    // (with the server plugin hiding the body someone looks out of: who looks out of whom, 20_render.js)
    if (selfHide && ran && t) viewerTags.set(t, (viewerTags.get(t) || "") + "_" + pe.slot);
  }
  for (const v of views.values()) guard("render", () => v.update(alpha));
  for (const v of views.values()) guard("hats", () => hatsDraw(v, now));
  // cameras and HUD
  // the HUD changes of one tick can run out before everybody is drawn (64 players): the next tick begins with the first who was left short. Always from the top, the last in the list had no HUD for up to a minute
  viewList.length = 0; for (const pe of rm.people.values()) viewList.push(pe);
  const n = viewList.length, from = viewFrom < n ? viewFrom : 0; let short = -1;
  for (let i = 0; i < n; i++) {
    const k = (from + i) % n, pe = viewList[k];
    const pk = parked.get(pe.slot);
    if (!pk) continue;
    guard("view", () => {
      if (pe.status === "playing" && pe.player && pe.arena) {
        const view = { player: pe.player, self: pe.player, arenaView: views.get(pe.arena) };
        if (view.arenaView) placeCamera(pk, view, alpha, pe.player.playerstate === "dead");
        if (ran) hudPlayer(pe.slot, pe.player, pe.arena, infoFor(pe, now));
      } else if (pe.status === "spectating" && pe.spec) {
        const a = rm.arenas[pe.spec.arena];
        const t = a && a.players.get(pe.spec.target);
        if (!t || !t.mo || t.spectating) {
          rm.fixSpectate(pe, 0);
          // nobody anywhere to look at: the round's clock and his WATCHING line instead of the HUD of whoever he was
          if (ran && !pe.spec.target && pe.spec.target !== 0) hudLobby(pe.slot, lobbyInfo(pe, now));
          return;
        }
        placeCamera(pk, { player: t, self: null, arenaView: views.get(a) }, alpha, true);
        if (ran) hudPlayer(pe.slot, t, a, infoFor(pe, now));
      }
    });
    if (short < 0 && hudBudget <= 0) short = k;
  }
  if (ran) viewFrom = short < 0 ? 0 : short;      // (no Doom tic, no HUD drawn: who was left short still waits)
  viewList.length = 0;
}

// once a minute during a round the console shows how long the script takes per server tick (a 64-tick server has
// 15.6 ms per tick for everything)
const scriptTime = { n: 0, ms: 0, max: 0, next: 0 };
const clockMs = typeof Date !== "undefined" && typeof Date.now === "function" ? () => Date.now() : null;

let inThink = false;
function think() {
  const t0 = clockMs ? clockMs() : 0;
  inThink = true; hudValidThink = false; thinkSerial++;
  hudBudget = CONFIG.HUD_BUDGET;
  const now = Instance.GetGameTime();
  try {
    guard("say", flushSays);
    if (cvarsAt && now >= cvarsAt) { cvarsAt = 0; guard("cvars", mapCvars); }
    let dt = now - lastTime;
    lastTime = now;
    if (!(dt > 0) || dt > 0.25) dt = 1 / 64;
    if (ready) guard("frame", () => frame(dt, now));
    if (ready) guard("hudguard", () => hudGuardTick(now));
    if (ready) guard("music", () => musicTick(now));
    if (ready) guard("stats", () => statTick(now));
    if (ready) guard("hats", () => hatsTick(now));
  } finally { inThink = false; hudValidThink = false; }
  if (clockMs && phase === "running") {
    const d = clockMs() - t0;
    scriptTime.n++; scriptTime.ms += d; if (d > scriptTime.max) scriptTime.max = d;
    if (!scriptTime.next) scriptTime.next = now + 60;
    else if (now >= scriptTime.next) {
      log(`script time: avg ${(scriptTime.ms / scriptTime.n).toFixed(1)} ms, max ${scriptTime.max} ms per server tick (${rm.people.size} players, ${rm.arenas.length} arenas)`);
      scriptTime.n = 0; scriptTime.ms = 0; scriptTime.max = 0; scriptTime.next = now + 60;
    }
  }
  Instance.SetNextThink(now);
}

// ---------------------------------------------------------------- CS2 hooks
Instance.SetThink(think);
Instance.OnActivate(() => { guard("init", init); Instance.SetNextThink(Instance.GetGameTime()); });
Instance.OnScriptReload({
  before: () => { guard("reload", () => cleanupRound(false)); return null; },
  after: () => { guard("hudwipe", hudWipe); guard("init", init); Instance.SetNextThink(Instance.GetGameTime()); },
});
Instance.OnRoundStart(() => guard("roundstart", () => {
  lateRespawns.clear(); respawnFailures = 0;                                  // a new round gives everybody a pawn: try the kills again
  if (realKillsBroken) { realKillsBroken = false; log("new round: real kills are tried again"); }
  hudGuard.soon(Instance.GetGameTime());
  if (phase !== "lobby") cleanupRound(true);
  startAt = Instance.GetGameTime() + 0.5;
  cvars(["mp_ignore_round_win_conditions 1"]); mapCvars();
}));
Instance.OnRoundEnd((ev) => guard("roundend", () => {
  if (phase === "running") endDoomRound();
  const w = ev && ev.winningTeam;
  log(`CS2 round ended: ${w === 2 ? "T win" : w === 3 ? "CT win" : "no winner (team " + w + ")"}, reason ${ev ? ev.reason : "?"}`);
}));
Instance.OnBeginRoundRestart(() => guard("restart", () => cleanupRound(true)));
Instance.OnPlayerDisconnect(({ playerSlot }) => guard("disconnect", () => dropPerson(playerSlot)));
// a stats plugin switches SERVER_STATS on (or off) for this map: RunScriptInput "mgstat_on" / "mgstat_off" on fdm_script
// a server plugin that hides each player's own body from them (CheckTransmit) switches the camera back to the eyes: 20_render.js
Instance.OnScriptInput("selfhide_on", () => guard("selfhide", () => { if (!selfHide) log("own body hidden by the server: camera at the eyes"); setSelfHide(true); }));
Instance.OnScriptInput("selfhide_off", () => guard("selfhide", () => setSelfHide(false)));
Instance.OnScriptInput("mgstat_on", () => guard("stats", () => statsSwitch(true)));
Instance.OnScriptInput("mgstat_off", () => guard("stats", () => statsSwitch(false)));
Instance.OnScriptInput("hudflip", () => guard("hudflip", hudFlip));   // test: 30_hud.js
// someone not in a game during a running round goes into one (or watches, if there's no place): their pawn is parked
function placeLateJoiner(pe, needAlive) {
  if (phase !== "running" || pe.status !== "none" || (pe.csTeam !== 2 && pe.csTeam !== 3)) return;
  const pawn = pawnOf(pe.slot);
  if (!pawn || (needAlive && !guard("alive", () => pawn.IsAlive()))) return;
  // !watch or idle: he watches the arenas. The angle he has now is the start, or the first look at it would count as moving the mouse
  if (pe.afk) { rm.spectate(pe); const pk = park(pe.slot); if (pk) pk.lastYaw = normAngle(pawn.GetEyeAngles().yaw); return; }
  if (rm.lateJoin(pe)) { park(pe.slot); if (pe.player && pe.player.mo) faceView(pe.slot, pe.player.mo.angle); }
  else if (pe.status === "spectating") park(pe.slot);
}

// joining or switching team can clear the player's HUD on their screen: draw all of it again
Instance.OnPlayerActivate(({ player }) => guard("activate", () => { scanPeople(true); const s = slotOfEntity(player); if (s !== undefined) hudReset(s); hudGuard.soon(Instance.GetGameTime()); }));
// CS2 sends OnPlayerReset (spawn) and OnPlayerTeamChanged for one team change in either order, so both use the
// team the player has now and only undo a place that no longer fits
Instance.OnPlayerTeamChanged(({ player }) => guard("team", () => {
  const slot = slotOfEntity(player);
  if (slot === undefined) return;
  scanPeople(true);
  hudReset(slot);
  hudGuard.soon(Instance.GetGameTime());
  forgetKills(slot);
  const pe = rm.person(slot);
  if (!pe) return;
  const onSide = pe.csTeam === 2 || pe.csTeam === 3;
  // ZE: a human or zombie who changes CS2 team leaves (a human counts as lost for the old side) and comes back for the
  // new side by the late-join rules (in practice a zombie hunting the other side's humans)
  if (onSide) pe.afk = pe.watching = false;                // (he chose a side, e.g. with a server's !join: he wants to play)
  const wrongSide = !rm.survival && pe.arena && pe.zeSide !== undefined && pe.zeSide !== pe.csTeam;
  if (pe.status !== "none" && (!onSide || wrongSide)) { rm.leaveArena(pe, "team change"); unpark(slot); }
  // watching only because there was no place with the old team: try again with the new one
  if (pe.status === "spectating" && !pe.arena && !pe.afk && phase === "running" && rm.canJoin(pe)) pe.status = "none";
  placeLateJoiner(pe, false);
}));
Instance.OnPlayerReset(({ player }) => guard("reset", () => {
  hudGuard.soon(Instance.GetGameTime());      // he may have watched somebody until now
  const slot = slotOfEntity(player);
  if (slot === undefined) return;
  if (lateRespawns.has(slot)) respawnSeen(slot);
  if (phase !== "running") return;
  scanPeople(true);
  const pe = rm.person(slot);
  if (!pe) return;
  if (pe.status === "playing" && pe.player) {
    park(slot);
    const k = pendingKills.findIndex((x) => x.victim === slot && x.done);
    if (k >= 0) pendingKills.splice(k, 1);
    if (k >= 0 || lateRespawns.has(slot)) respawnSeen(slot);
    pe.player.respawnGate = true; pe.player.respawnNow = true;
  } else if (pe.status === "none") {
    hudReset(slot);
    placeLateJoiner(pe, false);
  }
}));
Instance.OnPlayerKill(({ player }) => guard("cskilled", () => {
  const slot = slotOfEntity(player);
  if (slot === undefined) return;
  parked.delete(slot);
  const pe = rm.person(slot);
  if (!pe || pe.status !== "playing" || !pe.player || allowDamage.has(slot)) return;
  // killed by something outside Doom (admin slay, world): kill the Doom player too
  const p = pe.player;
  if (p.playerstate === "live" && pe.arena) {
    p.respawnGate = false;
    pe.arena.run(() => damageMobj(p.mo, null, null, 10000));
  }
}));
Instance.OnModifyPlayerDamage((event) => {
  const slot = slotOfEntity(event.player);
  if (slot !== undefined && allowDamage.has(slot)) return;
  if (phase === "running" || parked.has(slot)) return { abort: true };
});
Instance.OnPlayerChat(({ player, text }) => guard("chat", () => {
  if (!CONFIG.CHAT_COMMANDS || !player) return;
  const slot = player.GetPlayerSlot();
  const pe = rm.person(slot);
  const t = text.trim().toLowerCase();
  if (!player.IsBot()) sayHold();
  if (t.startsWith("!")) log(`chat command "${t}" from slot ${slot}`);
  // !watch: watch (spectate inside the game) until !back. No !spec (16 Dec 2026) and no !afk (27 Dec 2026): a server's plugin often owns
  // them and moves the player to CS2's spectator team (SlimeMG does); with !afk here too he stayed AFK on the map after the server's !join
  if (t === "!watch") {
    if (pe) { pe.afk = true; pe.watching = true; if (pe.status === "playing") { const a = pe.arena; rm.leaveArena(pe, "afk"); rm.spectate(pe, a); } }
  } else if (t === "!back") {
    // back into a game only when there is a place now; someone knocked out of a one-life round waits for the next
    if (pe) {
      pe.afk = pe.watching = false; rm.markActive(slot);
      if (pe.status === "spectating" && phase === "running" && rm.canJoin(pe)) {
        pe.status = "none";
        if (rm.lateJoin(pe) && pe.player && pe.player.mo) faceView(slot, pe.player.mo.angle);
      } else if (pe.status === "none") placeLateJoiner(pe, true);   // standing in the lobby (back from AFK)
    }
  } else if (t === "!hud scores" || t === "!hud scoreboard") {
    // per player: hide the Doom HUD while the scoreboard is open
    if (pe) {
      pe.hideOnScores = !(pe.hideOnScores !== undefined ? pe.hideOnScores : CONFIG.HIDE_HUD_ON_SCOREBOARD);
      if (pe.player) { pe.player.message = "HUD UNDER SCOREBOARD: " + (pe.hideOnScores ? "HIDDEN" : "SHOWN"); pe.player.messageTime = pe.arena ? pe.arena.leveltime : 0; }
    }
  } else if (t === "!hud" || t.startsWith("!hud ")) {
    // status bar size for this player: 85% (default) -> classic (full size) -> small (65%)
    // small (65%, default since 15 Dec 2026) -> normal (85%) -> classic (full size)
    const order = ["small", "normal", "classic"];
    const alias = { centre: "normal", center: "normal", middle: "normal", full: "classic", big: "classic", default: "small" };
    const want = alias[t.slice(5).trim()] || t.slice(5).trim();
    if (pe) {
      pe.hudPos = order.includes(want) ? want : order[(order.indexOf(pe.hudPos || "small") + 1) % order.length];
      if (pe.player) { pe.player.message = "STATUS BAR: " + ({ normal: "NORMAL", classic: "CLASSIC", small: "SMALL" })[pe.hudPos] + "  (!HUD TO CHANGE)"; pe.player.messageTime = pe.arena ? pe.arena.leveltime : 0; }
    }
  } else if (t === "!text" || t.startsWith("!text ")) {
    // size of the Doom font text lines for this player: normal -> large -> huge -> small -> tiny -> normal
    const order = ["normal", "large", "huge", "small", "tiny"];
    const alias = { big: "large", bigger: "huge", default: "normal", medium: "normal", little: "small" };
    const want = alias[t.slice(6).trim()] || t.slice(6).trim();
    if (pe) {
      pe.textSize = order.includes(want) ? want : order[(order.indexOf(pe.textSize || "normal") + 1) % order.length];
      if (pe.player) { pe.player.message = "TEXT SIZE: " + pe.textSize.toUpperCase() + "  (!TEXT TO CHANGE)"; pe.player.messageTime = pe.arena ? pe.arena.leveltime : 0; }
    }
  } else if (["!help", "!controls", "!hm", "!doom", "!fdm"].includes(t)) {   // !doom / !fdm: old names, still work
    // shown only on the HUD of whoever typed it (CS2 scripts can't send a private chat line); see infoFor / lobbyInfo
    if (pe) pe.helpUntil = Instance.GetGameTime() + CONFIG.HELP_SECONDS;
  }
}));
