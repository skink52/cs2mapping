// ------------------------------------------------------------------ 06_cfg_skins: player skins by side and class (overhaul 2, skins track)
// Extends CONFIG (00_config.js, 05_cfg_game2.js) without editing it. Mapping, sources, the port plan and the download shortlist:
// docs/SKINS.md. The game track wears them (applySkin / skinList in 20_players.js): list[p.slot % list.length] of the models the map
// holds (an mv_cache_N prop or LAYOUT.precache / LAYOUT.skins), so a model that is not cached is skipped, never set. An empty list (or
// one with nothing cached) falls back on RIFLEMAN (not for PILOT), then on CONFIG.UNIFORMS, then on the player's own agent.
// Keys: RIFLEMAN ASSAULT SUPPORT MEDIC SNIPER RTO AT (CONFIG.SKIN_KEY maps the classes), ARTILLERY (the battery crews), PILOT (role "air" or a
// pilot seat). Teams are numbers here: 10_util's T / CT are declared after this file.

// Where the models live. gm: converted GMod player models (create/playermodels, shadow build), shipped in the addon at their own path.
// agent: stock CS2 agents. The REAL agent is agents/models/...; characters/models/... is a one-bone placeholder (a box on a prop:
// cs2-gotchas, cs2mapTTT), and the cache prop must hold the very path the script sets (the script reads the prop's model name).
const SKN_GM = (slug) => "models/player/gmod/" + slug + "/" + slug + ".vmdl";
const SKN_AGENT = (folder, name) => "agents/models/" + folder + "/" + name + ".vmdl";

// ---- the models (16 Dec 2026). "now": in the mg_monsoon addon or stock. "next": see CONFIG.SKINS_NEXT below.
const SKN = {
  // now: Vietnam Player Models (Kuma Games via Blue_Skies, GMod 129903045), in the addon since November
  nva: SKN_GM("nva_soldier"),             // PAVN regular: olive drab, cloth-covered pith helmet, chest rig, pack
  vc: SKN_GM("vietcong_soldier"),         // VC main force: black pyjamas, boonie hat, chest rig, Ho Chi Minh sandals
  // now: Early 2000s U.S. Military (GMod 754145149), in the addon: PASGT helmet with goggles, woodland BDU, vest. The only US
  // combat model in the addon (anachronistic: woodland was 1981+, read as "a GI in green" at range)
  woodland: SKN_GM("soldier2_woodland"),
  // now, stock: boonie hat, woodland / tiger-ish greens, face paint. A Vietnam SEAL / LRRP silhouette at range (modern vest up close)
  st6Boonie: SKN_AGENT("ctm_st6", "ctm_st6_variantn"),
  diverBoonie: SKN_AGENT("ctm_diver", "ctm_diver_variantc"),   // SEAL Frogman "uniformed": boonie, camo, rebreather vest (cyan fittings)
  // next (converted in the library, not yet in the addon: copy + cache, docs/SKINS.md "Ship")
  bill: SKN_GM("bill_vietnam"),           // L4D2 Bill "Veteran" (Kemot44, 1785838055): M1 helmet + band, M69 flak vest, OG-107. Best US fit
  aviator: SKN_GM("marine_aviator"),      // USMC aviator (Sanikku, 563049398): flight helmet, green flight suit, survival vest
  soviet: SKN_GM("soviet"),               // Soviet rifleman (181009795): SSh-40 helmet, gymnastyorka; reads as a PAVN regular in a steel helmet
  // next (in the already downloaded 129903045 extract, not converted yet: no download needed)
  usHeliPilot: SKN_GM("vietnam_helicopter_pilot"),   // US Army helicopter pilot (the class the pack calls "US Helicopter Pilot")
  usMarine: SKN_GM("vietnam_us_marine"),             // US Marine, M1 helmet + flak vest
  // shipped 16 Dec 2026 (skink52 picked them from the contact sheet and the hitbox overlays): shadow conversions of Rising Storm 2 rips,
  // private use. Textures shared between variants (materials/models/player/gmod/ms_shared). docs/SKINS.md "Shipped (mv-0.9)".
  usArmy1: SKN_GM("ms_us_army_1"),        // Fritz's RS2 GIs (Mr. Blue's fix, 3706952186): M1 helmet with cover, OG-107, pack
  usArmy3: SKN_GM("ms_us_army_3"),
  usmc1: SKN_GM("ms_usmc_1"),             // the USMC variants: ERDL-style camo
  usmc2: SKN_GM("ms_usmc_2"),
  usPilot: SKN_GM("ms_us_pilot_1"),       // flight helmet with visor, chicken-plate vest
  // PAVN & ARVN (2383318576): regular with pack. 22 Dec: the pith helmet of the same pack (body group helmet 1) on the same body; the
  // bare-headed ms_pavn_infantry stays in the addon, no list and no cache prop names it
  pavnInf: SKN_GM("ms_pavn_inf_pith"),
  pavnOfficer: SKN_GM("ms_pavn_officer"), // khaki tunic and peaked cap
  pavnSf: SKN_GM("ms_pavn_sf"),           // camo hood and smock
  vc1: SKN_GM("ms_vc_1"),                 // RS2 Vietcong (Sleeping Sootman, 2385459724): black pyjamas, boonie, scarf
  vc5: SKN_GM("ms_vc_5"),
  pavnAir: SKN_GM("ms_pavn_airforce"),    // PAVN (3177224435) air force: the only NVA aircrew model found
};

// ---- now: only models in the addon (the four overhaul 1 uniforms, minus `us`, a navy service shirt) or stock
// The US navy-shirt model (`us`) is left out on purpose: it is a white-shirt service uniform, not 1968 field kit.
CONFIG.SKINS = {
  // mv-0.9 (16 Dec 2026): the shipped Rising Storm 2 shadow builds. list[slot % length], so two entries split a class between two looks.
  // A model the map has not cached is skipped (an older build without them falls back to UNIFORMS: nva / vc / woodland).
  2: {   // PAVN / VC
    RIFLEMAN: [SKN.pavnInf],
    ASSAULT: [SKN.vc1, SKN.vc5],          // sappers / main-force assault: the VC look
    SUPPORT: [SKN.pavnInf],
    MEDIC: [SKN.pavnOfficer],             // (24 Dec) khaki tunic and cap: an army doctor's look; no model with a medic's bag or armband is in the addon
    SNIPER: [SKN.pavnSf],                 // camo hood
    RTO: [SKN.pavnOfficer],
    AT: [SKN.vc5, SKN.vc1],
    ARTILLERY: [SKN.pavnOfficer, SKN.pavnInf],
    PILOT: [SKN.pavnAir],
  },
  3: {   // US
    RIFLEMAN: [SKN.usArmy1, SKN.usArmy3],
    ASSAULT: [SKN.usArmy3, SKN.usArmy1],
    SUPPORT: [SKN.usArmy1],
    MEDIC: [SKN.usmc2],                   // (24 Dec) a corpsman with the Marines
    SNIPER: [SKN.usmc1],
    RTO: [SKN.usmc2],
    AT: [SKN.usmc2, SKN.usmc1],
    ARTILLERY: [SKN.usArmy1, SKN.usArmy3],
    PILOT: [SKN.usPilot],
  },
};

// The last fallback (skinList: a list with nothing cached, PILOT included, wears CONFIG.UNIFORMS) without the navy shirt. This file
// owns what players wear, so it narrows the overhaul 1 uniforms here instead of in 00_config.js (game track told: docs/SKINS.md).
CONFIG.UNIFORMS = { 2: [SKN.nva, SKN.vc], 3: [SKN.woodland] };

// stock agents on or off (false: drop every agents/models path from the lists; a list left empty falls back as above)
CONFIG.SKINS_STOCK = true;

// ---- next: the lists once the ported models ship (docs/SKINS.md "Ship"). SKINS_NEXT_ON true: each non-empty list here REPLACES that
// key's list in CONFIG.SKINS. Safe to switch on before every model is in: uncached models are skipped, and a list with nothing cached
// falls back (RIFLEMAN, then UNIFORMS) as above; the "now" models are kept in these lists as the tail so a partial ship still varies.
CONFIG.SKINS_NEXT_ON = false;
CONFIG.SKINS_NEXT = {
  2: {
    SUPPORT: [SKN.nva, SKN.soviet],
    ARTILLERY: [SKN.soviet, SKN.nva],     // battery crews in steel helmets
  },
  3: {
    RIFLEMAN: [SKN.bill, SKN.usMarine, SKN.woodland],
    ASSAULT: [SKN.usMarine, SKN.bill],
    SUPPORT: [SKN.bill, SKN.usMarine],
    RTO: [SKN.usMarine, SKN.bill],
    AT: [SKN.usMarine, SKN.bill],
    ARTILLERY: [SKN.bill, SKN.woodland],
    PILOT: [SKN.usHeliPilot, SKN.aviator],
  },
};

if (CONFIG.SKINS_NEXT_ON) {
  for (const team of [2, 3]) {
    const next = CONFIG.SKINS_NEXT[team] || {};
    for (const key of Object.keys(next)) if (Array.isArray(next[key]) && next[key].length) CONFIG.SKINS[team][key] = next[key].slice();
  }
}
if (!CONFIG.SKINS_STOCK) {
  for (const team of [2, 3]) {
    const S = CONFIG.SKINS[team];
    for (const key of Object.keys(S)) S[key] = S[key].filter((m) => !m.startsWith("agents/models/"));
  }
}

// every model the lists can name (now + next): the cache list world-geo puts in out/cache_models.json (docs/SKINS.md "Cache")
CONFIG.SKINS_ALL = [...new Set([2, 3].flatMap((t) => [CONFIG.SKINS, CONFIG.SKINS_NEXT].flatMap((S) => Object.values(S[t] || {}).flat())))];
