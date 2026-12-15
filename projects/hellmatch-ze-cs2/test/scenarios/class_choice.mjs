// zombie class per life (16 Dec 2026, replaces the class choice): a person's zombie class is random each life and never the
// class of their previous life (the arenas have more than one class); it is drawn at death, and the HUD bottom line while
// rising reads "RISING AS <AN IMP|A DEMON|A LOST SOUL>" (no key hint); R / right click / F while dead change nothing; the
// same keys on a live zombie are its ability. The status-bar face of a zombie player is the demon mask (f42-f52), never
// for a human; a human's face stays f0-f41. Run: 4 humans + 4 bots, 40 s.
import { pe, killDoom, liveZombie, timeline, invariants, checker } from './_lib.mjs';
import { god } from './_lib.mjs';
const { probs, want } = checker();
const IN = { ATTACK2: 512, RELOAD: 1024, LOOK_AT_WEAPON: 4096 };
const press = (api, slot, b) => { const c = api.ctrl(slot); if (c && c.pawn && c.pawn.valid !== false) c.pawn.buttons |= b; else probs.add(`slot ${slot}: no pawn to press with at ${api.time.toFixed(2)}`); };
const RISING = { IMP: 'RISING AS AN IMP', DEMON: 'RISING AS A DEMON', LOSTSOUL: 'RISING AS A LOST SOUL' };
const NAMES = { IMP: 'IMP', DEMON: 'DEMON', LOSTSOUL: 'LOST SOUL' };
let list = null, c0 = null, c1 = null, c2 = null;
const lives = new Map();   // slot -> [class of each zombie body, in order]
const faces = { zombie: new Set(), human: new Set() };
const steps = timeline([
  [6, (api) => { killDoom(api, 1, null); api.log('CT human slot 1 killed by the world'); }],
  [12, (api) => {
    want(liveZombie(api, 1), 'slot 1 is a live zombie by 12 s');
    const x = pe(api, 1);
    list = api.dbg().rm.classList(x.arena);
    want(list.length > 1, `the arena has more than one class: ${list.join(',')}`);
    c0 = x.player && x.player.zclass;
    want(x.zeClassPick === undefined, 'no class pick is kept on the person any more');
    api.log(`slot 1 rose as ${c0} (classes ${list.join(',')})`);
  }],
  [13, (api) => { killDoom(api, 1, null); api.log('zombie slot 1 killed'); }],
  [13.3, (api) => {
    const z = pe(api, 1).player;
    c1 = z && z.zclass;
    want(z && z.playerstate !== 'live', 'slot 1 is dead / rising at 13.3 s');
    want(c1 && c1 !== c0, `the next body's class is drawn at death and differs from the last life: ${c0} -> ${c1}`);
    const line = api.hudLine(1, 'fdm_spec', 32);
    want(line === RISING[c1], `HUD while rising: "${line}" (want "${RISING[c1]}")`);
  }],
  [13.5, (api) => press(api, 1, IN.RELOAD)],
  [13.65, (api) => press(api, 1, IN.ATTACK2)],
  [13.8, (api) => press(api, 1, IN.LOOK_AT_WEAPON)],
  [13.95, (api) => {
    want(pe(api, 1).player.zclass === c1, `R, right click, F while dead change nothing: ${pe(api, 1).player.zclass}, want ${c1}`);
    const line = api.hudLine(1, 'fdm_spec', 32);
    want(line === RISING[c1], `HUD after the keys: "${line}" (want "${RISING[c1]}")`);
  }],
  [22, (api) => {
    want(liveZombie(api, 1), 'slot 1 rose again by 22 s');
    const z = pe(api, 1).player;
    want(z && z.zclass === c1 && z.mo && z.mo.info.key === 'ZPLAYER_' + c1, `second body is the class drawn at death: ${z && z.zclass} / ${z && z.mo && z.mo.info.key}`);
    const line = api.hudLine(1, 'fdm_spec', 32);
    want(line.startsWith(NAMES[c1] + '  '), `live HUD shows the class and its ability: "${line}"`);
  }],
  [23, (api) => press(api, 1, IN.RELOAD)],
  [23.3, (api) => want(pe(api, 1).player.zclass === c1, 'R on a live zombie is the ability, not a class change')],
  [25, (api) => { killDoom(api, 1, null); api.log('zombie slot 1 killed again (no keys this time)'); }],
  [34, (api) => {
    want(liveZombie(api, 1), 'slot 1 rose a third time by 34 s');
    c2 = pe(api, 1).player.zclass;
    want(c2 !== c1, `third body differs from the second: ${c1} -> ${c2}`);
    api.log(`slot 1 lives: ${(lives.get(1) || []).join(' -> ')}`);
  }],
]);
function watch(api) {
  for (const s of [0, 1, 2, 3]) {
    const x = pe(api, s), p = x && x.player;
    if (!p) continue;
    // each new zombie body: its class differs from the body before
    if (p.zclass && p.playerstate === 'live' && p.mo && p.zeSpawns !== p._seenSpawns) {
      p._seenSpawns = p.zeSpawns;
      const l = lives.get(s) || []; lives.set(s, l);
      if (l.length && l[l.length - 1] === p.zclass) probs.add(`slot ${s}: two lives in a row as ${p.zclass} (t=${api.time.toFixed(1)})`);
      l.push(p.zclass);
    }
    const cls = api.hudClass(s, 'fdm_face');
    if (!cls) continue;
    const i = +cls.slice(1);
    if (!/^f\d+$/.test(cls) || i < 0 || i > 52) { probs.add(`slot ${s}: face class ${cls} outside f0-f52`); continue; }
    if (p.zclass) { if (i >= 42) faces.zombie.add(i); if (i < 42 && p.faceTic !== undefined && p.faceIdx === i) probs.add(`slot ${s}: zombie ${p.zclass} shows the human face f${i}`); }
    else { faces.human.add(i); if (i >= 42) probs.add(`slot ${s}: human shows the zombie mask f${i}`); }
  }
}
export default {
  setup(api) { for (const s of [0, 1, 2, 3]) api.manual.add(s); },
  tick(api) { god(api); steps(api); watch(api); invariants(api, probs); },
  check(api) {
    // every zombie player (bots included) is one of the arena's classes
    for (const a of api.dbg().rm.arenas) for (const p of a.players.values()) if (p.zclass && !list.includes(p.zclass)) probs.add(`${p.name} has class ${p.zclass}`);
    const z = [...faces.zombie].sort((x, y) => x - y), h = [...faces.human].sort((x, y) => x - y);
    console.log(`[scenario] faces seen: zombies ${z.join(',')} | humans ${h.join(',')}`);
    if (!z.length) probs.add('no zombie face seen');
    if (!z.includes(52)) probs.add(`the broken mask (f52) never showed on a dead zombie: ${z.join(',')}`);
    if (!h.length) probs.add('no human face seen');
    return [...probs];
  },
};
