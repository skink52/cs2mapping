// A lap that is taken back by reversing over the line takes its times with it: the next crossing must not count as a lap of a few seconds (27 Dec 2026). node tools/build.mjs first. AI-generated (Claude)
const G = require('../build/core_test.cjs'), T = { cp: [0, 1, 2] }, c = Object.create(G.Car.prototype), at = (s) => s * G.TICRATE; let bad = 0;
const ck = (n, ok) => { if (!ok) bad++; console.log((ok ? 'ok   ' : 'FAIL ') + n); };
Object.assign(c, { nextCp: 3, lapsDone: 0, lapStart: 0, bestLap: 0, lastLap: 0, lapWas: 0, bestWas: 0, fx: 0 });
c.crossStart(T, 1, at(20)); ck('a lap of 20 s', c.lapsDone === 1 && c.lastLap === 20 && c.bestLap === 20);
c.crossStart(T, -1, at(22)); ck('back over the line: the lap and its times are gone', c.lapsDone === 0 && c.bestLap === 0 && c.lapStart === 0);
c.crossStart(T, 1, at(25)); ck('over it again: 25 s, not 5', c.lapsDone === 1 && c.lastLap === 25 && c.bestLap === 25);
process.exit(bad ? 1 : 0);
