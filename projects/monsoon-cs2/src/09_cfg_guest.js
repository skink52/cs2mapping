// ------------------------------------------------------------------ 09_cfg_guest: the map's guest (37_guest.js)
// (26 Dec 2026, playtest 15) A map may house a guest with a script of his own. Whoever harms him dies at once. His script sees it and says who; this one only does it.
// ON false: the input does nothing. CLASS: what the entity that calls (he himself) is. Its targetname is his name and stands in the feed: "<player> hurt <Name>."; a targetname
// "guest:<words>" gives other words ("_" = a space). NOT: names of the map's own things, which never call. REACH: u; nobody further from him than this is meant.
// FREE: deaths of this kind a player and round that cost his side no ticket
// The storm: a timer in the map lights the clouds and also sends a full-screen env_fade (mv_lightning_flash, renderamt 13 = meant as 5 %). CS2 draws it at about 70 %
// whatever the amount says (seen 27 Dec 2026), indoors too. false = the fade is taken out of the map, the clouds go on; true = as the map has it
CONFIG.SCREEN_LIGHTNING = false;
CONFIG.GUEST = { ON: true, CLASS: "prop_dynamic", NOT: "mv_", WORDS: "guest:", REACH: 300, FREE: 1, TEXT_MAX: 40, NAME_MAX: 24 };
