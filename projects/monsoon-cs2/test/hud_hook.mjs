// hud_hook.mjs: what skink52 asked of the message lines and the class tag on 24 Dec, watched on every human's screen through a whole game:
//   node test/mock.mjs 14 300 humans=8 hook=test/hud_hook.mjs
// the plate of a message is the one its text fits (out/hud.json "adv", "msg"); the class tag carries no weapon and is gone HUDCFG.TAG_SECS after it last said
// something new; the capture prompt stands with its short plate.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
export function makeHook(E) {
  const H = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '../out/hud.json'), 'utf8')), P = (c) => E.D().players.get(c.slot), n = { msgs: {}, tagOn: 0, foot: 0, tags: new Set(), worst: 0 }, since = new Map();
  const step = (id, t) => { let w = 0; for (const ch of t) w += H.adv[ch.charCodeAt(0) - 32] || 1000; w = w * H.msg.font / 1000 + H.msg.ls * t.length; let k = 0; while (k < 2 && w > H.msg[id][k]) k++; if (w > H.msg[id][2] + 40) E.fail('"' + t + '" is wider than the widest plate of ' + id); return 'w' + k; };
  return {
    act() {},
    after() {
      for (const c of E.ctls) {
        const p = c && !c.bot && !c.gone && !c.spec && P(c); if (!p || !p.hud || p.hudDirty) continue;
        const on = (id) => { const r = p.hud.get(id); return !!r && r.c.show === true; };
        for (const id of ['mv_prompt', 'mv_toast']) if (on(id)) {
          const t = E.hudText(c.slot, id + '_text'), w = p.hud.get(id).s.w; if (!t) continue;
          n.msgs[id + ' ' + w] = (n.msgs[id + ' ' + w] || 0) + 1; if (w !== step(id, t)) E.fail(id + ' "' + t + '" has the plate ' + w + ', not ' + step(id, t));
        }
        if (!p.deployed || p.heli || p.board || p.mount >= 0 || c.pawn.hp <= 0) continue;
        n.foot++;
        if (!on('mv_status')) { since.delete(c.slot); continue; }
        const t = E.hudText(c.slot, 'mv_st_role'), q = since.get(c.slot); n.tagOn++; n.tags.add(t);
        if (!/^((INFANTRY|SNIPER|SUPPORT|MEDIC|PILOT|GUNNER)(  \d+ PTS)?|\d+ PTS  \+\d+( (KILL|ASSIST|BOUNTY|FLAG|DEFEND|HELI|GUN|SPOT|REPAIR|AMMO|HEAL|FIELD))?)$/.test(t)) E.fail('the class tag says "' + t + '"');
        if (!q || q.t !== t || q.life !== p.deployedAt) since.set(c.slot, { t, life: p.deployedAt, at: E.time() });
        else { const s = E.time() - q.at; n.worst = Math.max(n.worst, s); if (s > E.D().CONFIG.HUDCFG.TAG_SECS + 1.1) E.fail('the class tag "' + t + '" stands for ' + s.toFixed(1) + ' s'); }
      }
    },
    end() {
      if (!n.msgs['mv_prompt w0'] || !n.msgs['mv_toast w0'] || !n.tagOn) E.fail('hud_hook saw too little: ' + JSON.stringify(n.msgs) + ', tag ' + n.tagOn);
      console.log('HUD: plates ' + JSON.stringify(n.msgs) + '; class tag up ' + Math.round(100 * n.tagOn / Math.max(1, n.foot)) + ' % of the time on foot, at most ' + n.worst.toFixed(1) + ' s for one text: ' + [...n.tags].join(', '));
    },
  };
}
