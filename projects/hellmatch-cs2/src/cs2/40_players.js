// ---------------------------------------------------------------- CS2 pawns: parking, camera, input
// While someone plays, their CS2 pawn stands frozen in a sealed booth, the script reads its
// buttons and eye angles, and their view is a custom camera moved to the Doom player's eyes.

const parked = new Map();     // slot -> { pawn, cam, booth, camMode, lastYaw, lastPitch, edges }
let boothEnt;

function boothPos(slot) {
  boothEnt = live(boothEnt) || live(Instance.FindEntityByName(CONFIG.BOOTH));
  const o = boothEnt ? boothEnt.GetAbsOrigin() : { x: 0, y: 0, z: -14000 };
  const col = slot % 8, row = Math.floor(slot / 8) % 8;
  return { x: o.x + (col - 3.5) * 80, y: o.y + (row - 3.5) * 80, z: o.z + 4 };
}

function park(slot) {
  const pawn = pawnOf(slot);
  if (!pawn) return undefined;
  let pk = parked.get(slot);
  if (pk && pk.pawn === pawn && live(pk.cam)) return pk;
  const booth = boothPos(slot);
  guard("park", () => {
    pawn.Teleport({ position: booth, velocity: { x: 0, y: 0, z: 0 } });
    pawn.SetMoveType(CSMoveType.NONE);
    pawn.DestroyWeapons();
  });
  // the engine draws the local player's own body under a custom camera: make the pawn fully transparent
  if (CONFIG.HIDE_OWN_BODY) guard("hidebody", () => pawn.SetColor({ r: 255, g: 255, b: 255, a: 0 }));
  let cam;
  guard("camera", () => {
    cam = live(pawn.GetCustomCamera());
    if (cam) { cam.SetParent(undefined); cam.SetMode(CustomCameraMode.CONTROLLED_POSITION); }
  });
  if (!cam) warnOnce("nocam", "GetCustomCamera returned nothing - players will see their pawn's own view");
  pk = { pawn, cam, booth, camMode: CustomCameraMode.CONTROLLED_POSITION, lastYaw: 0, lastPitch: 0, edges: { next: false, prev: false }, lockYaw: null, lockUntil: 0 };
  parked.set(slot, pk);
  if (CONFIG.HIDE_CS_HUD) guard("hidehud", () => Instance.ClientCommand(slot, "cl_draw_only_deathnotices 1"));
  return pk;
}

function unpark(slot) {
  const pk = parked.get(slot);
  parked.delete(slot);
  hudOff(slot);
  if (CONFIG.HIDE_CS_HUD) guard("showhud", () => Instance.ClientCommand(slot, "cl_draw_only_deathnotices 0"));
  if (!pk) return;
  guard("unpark", () => {
    if (live(pk.cam)) { pk.cam.SetMode(CustomCameraMode.DISABLED); if (live(pk.pawn)) pk.cam.SetParent(pk.pawn); }
    if (live(pk.pawn) && pk.pawn.IsAlive()) pk.pawn.SetMoveType(CSMoveType.WALK);
    if (CONFIG.HIDE_OWN_BODY && live(pk.pawn)) pk.pawn.SetColor({ r: 255, g: 255, b: 255, a: 255 });
  });
}


// called every server tick for players in an arena (pawn already checked this tick): sample input.
// Edge presses (weapon switch) every tick; the rest only when a Doom tic follows (sampleAll)
const IN_FORWARD = CSInputs.FORWARD, IN_BACK = CSInputs.BACK, IN_LEFT = CSInputs.LEFT, IN_RIGHT = CSInputs.RIGHT, IN_ATTACK = CSInputs.ATTACK;
const IN_WALK = CSInputs[CONFIG.WALK_KEY];
const IN_USE = CONFIG.USE_KEYS.map((k) => CSInputs[k]);
const IN_NEXT = CONFIG.NEXT_WEAPON.map((k) => CSInputs[k]);
const IN_PREV = CONFIG.PREV_WEAPON.map((k) => CSInputs[k]);
// One call can ask about several keys. It almost certainly means "any of them", but that isn't documented, so the script finds out
// from the first time exactly one of the keys is down (as Space Racer does): until then, and for good if it means something else,
// each key is asked about on its own. Once known, keys that are rarely down cost one call for all of them.
const EDGE_KEYS = IN_NEXT.concat(IN_PREV), RARE_KEYS = [IN_BACK].concat(IN_USE);
const orKeys = (a) => a.reduce((m, k) => m | k, 0);
const EDGE_MASK = orKeys(EDGE_KEYS), RARE_MASK = orKeys(RARE_KEYS);
let edgeAny = null, rareAny = null;   // null = not known yet, true = "any of these", false = it doesn't mean that
function learnMask(what, ask) {
  let any = false;
  try { any = !!ask(); } catch (err) { /* not accepted: one key at a time */ }
  log("input masks (" + what + ") mean " + (any ? "any of these keys" : "something else: keys are read one at a time"));
  return any;
}
const oneBit = (m) => m !== 0 && (m & (m - 1)) === 0;
function sampleInput(slot, p, pk, sampleAll, now) {
  const pawn = pk.pawn;
  if (edgeAny !== true || pawn.WasInputJustPressed(EDGE_MASK)) {
    let m = 0;
    for (let i = 0; i < IN_NEXT.length; i++) if (pawn.WasInputJustPressed(IN_NEXT[i])) { pk.edges.next = true; m |= IN_NEXT[i]; }
    for (let i = 0; i < IN_PREV.length; i++) if (pawn.WasInputJustPressed(IN_PREV[i])) { pk.edges.prev = true; m |= IN_PREV[i]; }
    if (edgeAny === null && oneBit(m)) edgeAny = learnMask("pressed", () => pawn.WasInputJustPressed(EDGE_MASK));
  }
  // view angles every tick (the view lock after a teleport and AFK turning both follow them)
  const ang = pawn.GetEyeAngles();
  let yaw = normAngle(ang.yaw);
  if (pk.lockYaw !== null) {
    // after a teleport the client needs a moment to accept the new view angle
    if (now < pk.lockUntil && Math.abs(angleDiff(yaw, pk.lockYaw)) > 2) yaw = pk.lockYaw;
    else pk.lockYaw = null;
  }
  p.cmd.angle = yaw;
  p.pitch = ang.pitch;
  const turned = Math.abs(angleDiff(pk.lastYaw, yaw)) > 2 || Math.abs(ang.pitch - pk.lastPitch) > 2;
  pk.lastYaw = yaw; pk.lastPitch = ang.pitch;
  if (!sampleAll) return turned;
  // back and the use keys are rarely down: one call for all of them
  const rare = rareAny !== true || pawn.IsInputPressed(RARE_MASK);
  const fwd = pawn.IsInputPressed(IN_FORWARD) ? 1 : 0, back = rare && pawn.IsInputPressed(IN_BACK) ? 1 : 0;
  const left = pawn.IsInputPressed(IN_LEFT) ? 1 : 0, right = pawn.IsInputPressed(IN_RIGHT) ? 1 : 0;
  const walk = (fwd || back || left || right) && pawn.IsInputPressed(IN_WALK);   // (standing still: walking or running is the same)
  p.cmd.forwardmove = (fwd - back) * (walk ? 25 : 50);
  p.cmd.sidemove = (right - left) * (walk ? 24 : 40);
  let buttons = 0;
  if (pawn.IsInputPressed(IN_ATTACK)) buttons |= BT_ATTACK;
  let down = back ? IN_BACK : 0;
  if (rare) for (let i = 0; i < IN_USE.length; i++) if (pawn.IsInputPressed(IN_USE[i])) { buttons |= BT_USE; down |= IN_USE[i]; if (rareAny !== null) break; }
  if (rareAny === null && oneBit(down)) rareAny = learnMask("held", () => pawn.IsInputPressed(RARE_MASK));
  p.cmd.buttons = buttons;
  return fwd || back || left || right || buttons || turned;
}

function applyEdges(p, pk) {
  if (pk.edges.next) { cycleWeapon(p, 1); pk.edges.next = false; }
  if (pk.edges.prev) { cycleWeapon(p, -1); pk.edges.prev = false; }
}

function faceView(slot, yaw) {
  const pk = parked.get(slot);
  if (!pk || !live(pk.pawn)) return;
  guard("eyeangles", () => pk.pawn.SetEyeAngles({ pitch: 0, yaw, roll: 0 }));
  pk.lockYaw = normAngle(yaw);
  pk.lockUntil = Instance.GetGameTime() + 0.35;
}

// camera placement for a player looking through a Doom player's eyes (their own or a spectated one)
// (the position / angle objects are reused: the engine copies them during the call)
const camPos = { x: 0, y: 0, z: 0 }, camAng = { pitch: 0, yaw: 0, roll: 0 }, camMove = { position: camPos }, camMoveAng = { position: camPos, angles: camAng };
function placeCamera(pk, player, self, v, alpha, controlled) {
  if (!pk.cam || pk.camDead) return;
  const mo = player.mo;
  if (!mo) return;
  let x = mo.x, y = mo.y, z = player.viewz;
  if (!mo.teleported && alpha < 1) {
    x = mo.px + (mo.x - mo.px) * alpha;
    y = mo.py + (mo.y - mo.py) * alpha;
    const pz = player.pviewz !== undefined ? player.pviewz : z;
    z = pz + (z - pz) * alpha;
  }
  // the eye sits a little in front of the marine's chest so players never look out through their own model
  // (with the server plugin hiding each player's own marine from them, the eye stays at the marine's centre: see 20_render.js)
  if (CONFIG.EYE_FORWARD && !selfHide) { const a = mo.angle * Math.PI / 180; x += Math.cos(a) * CONFIG.EYE_FORWARD; y += Math.sin(a) * CONFIG.EYE_FORWARD; }
  camPos.x = v.off[0] + x; camPos.y = v.off[1] + y; camPos.z = v.off[2] + z * ZSCALE;
  // no IsValid() every tick: a camera removed under us makes the call throw (or do nothing); it is checked then
  try {
    if (controlled) {
      setCamModeLive(pk, CustomCameraMode.CONTROLLED);
      camAng.pitch = self ? 0 : Math.max(-60, Math.min(60, player.pitch || 0)); camAng.yaw = mo.angle;
      pk.cam.Move(camMoveAng);
    } else {
      setCamModeLive(pk, CustomCameraMode.CONTROLLED_POSITION);
      pk.cam.Move(camMove);
    }
  } catch (err) { if (!live(pk.cam)) pk.camDead = true; else throw err; }
}
// setCamMode for a camera already in use this tick
function setCamModeLive(pk, mode) {
  if (pk.camMode === mode) return;
  pk.cam.SetMode(mode); pk.camMode = mode;
}
