// ------------------------------------------------------------------ 09_cfg_sound: which sound entities the map has and how often they may start (plan section 9)
// Two sets of point_soundevent: cf_snd_<event> plays without a place, to everybody (StartSound) or to one man (StartSoundOnSingleClient);
// cf_snd3d_<event>_<1..pool> is put at the place and started. The generator reads pool and r from here, so one table is enough.
CONFIG.SOUND = {
  ON: true, STARTS: 16, OLD: 0.5,     // starts a tick for the whole server; a start that waited longer than OLD s is dropped
  VOICES: 3, VOICE_T: 1,              // warnings a man gets within VOICE_T s on the flat route; the first in the order below win
  // pool = positioned copies in the map (0 = none); gap = s between two starts of it anywhere; r = u it is heard, for the sound event's own curve
  EVENTS: {
    whistle: { pool: 2, gap: 0, r: 1200, pr: 0 }, lock: { pool: 0, gap: 0, r: 0, pr: 1 }, siren: { pool: 0, gap: 5, r: 0, pr: 2, all: true }, gsdown: { pool: 0, gap: 1, r: 0, pr: 2, all: true },
    tanknear: { pool: 4, gap: 0, r: 1800, pr: 3 }, tankreload: { pool: 3, gap: 0, r: 900, pr: 3 }, drone: { pool: 1, gap: 1, r: 6000, pr: 5, all: true },
    tankfire: { pool: 3, gap: 0, r: 8000, pr: 2 }, mgfire: { pool: 8, gap: 0.03, r: 4500, pr: 4 }, boom: { pool: 5, gap: 0.03, r: 3000, pr: 3 }, bigboom: { pool: 2, gap: 0.1, r: 6000, pr: 2 }, tankboom: { pool: 2, gap: 0, r: 9000, pr: 1 }, bump: { pool: 2, gap: 0.2, r: 900, pr: 5 },
    tankstart: { pool: 1, gap: 0.5, r: 1500, pr: 5 }, rocket: { pool: 3, gap: 0, r: 5500, pr: 2 }, missile: { pool: 2, gap: 0, r: 5500, pr: 2 }, motorlit: { pool: 3, gap: 0, r: 3600, pr: 3 }, aafire: { pool: 2, gap: 0.05, r: 4000, pr: 4 },
    g25: { pool: 2, gap: 0.05, r: 6000, pr: 4 }, g40: { pool: 2, gap: 0.05, r: 6000, pr: 4 }, g105: { pool: 1, gap: 0.5, r: 8000, pr: 2 }, flare: { pool: 1, gap: 0.5, r: 5000, pr: 4 },
    riflefire: { pool: 3, gap: 0.03, r: 4200, pr: 4 }, smgfire: { pool: 2, gap: 0.03, r: 2800, pr: 4 }, snipefire: { pool: 1, gap: 0.05, r: 6000, pr: 4 }, pistolfire: { pool: 1, gap: 0.05, r: 2600, pr: 4 },      // the bike passenger's own weapon
    weld: { pool: 2, gap: 0.3, r: 900, pr: 5 },
    // what a hit sounds like (boomAt, 42_blast.js): each is a near bang, a low push, falling bits and an echo from far off, all started by the one event (tools/cf_sounds.py LAYERS)
    rkhit: { pool: 4, gap: 0.03, r: 7000, pr: 2 }, rkarmour: { pool: 3, gap: 0.03, r: 7000, pr: 2 }, shellhit: { pool: 4, gap: 0.03, r: 9000, pr: 1 }, minehit: { pool: 2, gap: 0.05, r: 7500, pr: 1 }, bighit: { pool: 2, gap: 0.1, r: 11000, pr: 1 },
    crumble: { pool: 2, gap: 0.3, r: 3600, pr: 2 },          // a wall pushed in by a tank: stone, no bang
  },
  // names the parts use -> the event that plays
  SAME: { boomat: "boom", g40hit: "boom", g105hit: "bigboom", gscrash: "bigboom", tankbump: "bump", wreckbreak: "bump" },
};
