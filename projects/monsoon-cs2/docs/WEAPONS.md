# mg_monsoon weapons: era loadouts and earned upgrades (playtest 1, finding 19)

AI-generated (Claude) for skink52. Batch G of [PLAYTEST_1.md](PLAYTEST_1.md); progress in [FIX_PT1_G.md](FIX_PT1_G.md).
Status words as `docs/reference/compatibility.md`: everything here is **simulated** (mock engine) or **compiled** at most.

**Overhaul 6 S4 (19 Dec 2026): no weapon aboard a helicopter.** A helicopter seat now takes the knife as well as the kit (its swing
sparked off the hull); a human door gunner holds only the empty dummy MG. Everything comes back on the way out. Since the
integration pass (20 Dec) the emplaced guns and the plotting board stow bare too (MOUSE1 swung the knife into the gun). Simulated only (docs/SCRIPT.md "Knife sparks and the skin gate").

## Overhaul 6 (S2, 19 Dec 2026): weapon progression and score currency (current rules)

From skink52's Playtest 7 feedback: players start on weaker weapons and earn the AK-47, the M4A4 or M4A1-S, and the AWP with their score;
the same points buy the pilot seat. **Checked how far:** generated and simulated (mock `scenario=weapons` / `scenario=server`, the mock
suite, the plugin's unit tests, `sim_balance`); **nothing here has run in CS2.** The sections below this one describe the batch G / overhaul 4
system this replaces; where they disagree, this section wins.

**Loadouts (`CONFIG.KITS`).** Stock CS2 names, as the feedback asked:

| Kit | NVA (T) | US (CT) | Who | Needs |
|---|---|---|---|---|
| `rifle` (start) | Galil AR `weapon_galilar` | FAMAS `weapon_famas` | INFANTRY (S3; was RIFLEMAN, RTO) | nothing |
| `ak` (upgrade) | AK-47 `weapon_ak47` | M4A4 `weapon_m4a1` | INFANTRY | the `rifle` unlock, 10 points |
| `m4s` (upgrade, US pick) | (AK-47) | M4A1-S `weapon_m4a1_silencer` | INFANTRY | the same `rifle` unlock: the US player picks either and swaps free at a rack |
| `scout` (start) | SSG 08 `weapon_ssg08` | SSG 08 | SNIPER (S3: 5 a side) | nothing |
| `awp` (upgrade) | AWP `weapon_awp` | AWP | SNIPER | the `awp` unlock, 14 points; buying it as a rifleman makes him SNIPER while the class has room |
| `mg` | RPD | M60 | SUPPORT (S3: 4 a side, the ammo crate) | nothing |
| `at` | RPG-7 | M79 | the AT bots only (S3: ANTI-TANK left the classes; `aiOnly`) | |
| ~~`carbine`~~ | ~~K-50M / MP7~~ | | removed in S3 with the ASSAULT class | |

Gone: the marksman kit (SKS / M14: `weapon_galilar` is the T rifle now; `!marksman`, `!m14`, `!sks` pick the SSG 08), the shotgun and
the old scoped `sniper` unlock (Mosin PU / M21). Chat: `!rifle` (`!galil`, `!famas`), `!ak` / `!m4` (the M4A4), `!m4s` (M4A1-S), `!sniper`
(the SSG 08, or the AWP once bought), `!awp`, `!mg` (S3: `!at` now picks INFANTRY).

**Points (`CONFIG.REQ`, the score is the currency):**

| Earned for | Points |
|---|---|
| a kill | 2 (+1 bounty on a man carrying an upgrade) |
| an assist (30+ damage to a man someone else killed within 10 s) | 1 |
| a flag capture (every man in the circle when it flips) | 4 |
| a defence (a kill within 450 u of a flag your side holds) | 2 (`CONFIG.GAME.DEFEND_REQ`) |
| an enemy helicopter destroyed | 6 |
| a resupply given (S3's ammo crate, once per teammate refilled, each teammate once per 30 s per crate: `reqResupply`) | 1 |
| an enemy gun knocked out / a fire-mission assist / a gun repaired | 2 / 1 / 1 |

Cap 30, 6 carried into the next round. The side 60+ tickets behind earns x1.3, and the remainder is kept (`p.rqFrac`, hundredths; the
plugin's `Account.Frac` does the same sum), so a 2-point kill pays 2, 3, 2, 3 ... (2.6 on average), not 3 every time.

**Unlocks (`CONFIG.UNLOCKS`, one purchase each, for the round):** `rifle` 10, `pilot` 12 (the PILOT class: a human cannot be PILOT
without it; `!pilot` / `!air` / `!class pilot` buys it on the spot with 12 points, else says the price; refused while every pilot place of
his side is taken), `awp` 14, `grenades` 6 (the frag pouch, kept from batch G). The unlocks end with the round (a PILOT goes back to
RIFLEMAN until he buys the seat again) and everything, points included, resets at a map change (a new script; the plugin's `OnMapStart`).
Bots buy the rifle, the pouch and (one a side) the AWP, never the pilot seat (the AI director flies them); the AWP by the humans' rule
(review S2-A5): a SNIPER bot on the SSG 08 upgrades, a rifle bot buys it only while the SNIPER class has room and becomes the SNIPER.

**Where to buy (review S2-A2):** the armory card, F at a field rack **or in the briefing room** (F opens / steps, E buys; the plan's
"a key in the lobby"), or chat (`!armory <word>`, `!pilot`) anywhere. The MOUSE1 / MOUSE2 class picker in the briefing room does not
sell: it skips a PILOT without the seat, so cycling classes never spends points; the class list (`!class`) shows the seat's price.

**HUD:** the points are the small number at the end of the class tag, `RIFLEMAN  FAMAS  12 PTS` (`mv_st_role`, under the radar: no new HUD
id, no `tools/mv_hud.py` change). On screen they are "POINTS" / "PTS" everywhere (`!req` = "12 POINTS", the armory card "ARMORY  12
POINTS"); the word "REQ" is no longer shown. The armory card (F at a rack) lists RIFLE M4A4, RIFLE M4A1-S, PILOT, AWP, FRAG POUCH for
the US (4 lines for the NVA: one rifle line).

**vdata (closed in the integration pass, 20 Dec 2026, review S2-A1):** `tools/mv_weapons.py` now leaves every S2 loadout class
stock: Galil AR, FAMAS, SSG 08, M4A4, M4A1-S, AWP (its `STOCK` list; `--check` fails if any edit reaches one of them). Per weapon, with
the era theme weighed against the S2 role:

| Class | Was (batch G era stats) | Now | Why |
|---|---|---|---|
| `weapon_galilar` (T starter) | SKS: semi-auto, 10 rounds, 46 damage, iron-sight zoom | **stock Galil AR** (auto, 35, 30 dmg) | S2 starts every rifleman on an automatic rifle; a 10-round semi-auto starter against the US FAMAS would hand the NVA a marksman rifle, not the "weaker start" the feedback asked for. No SKS model exists (stock Galil model either way), so the era look was only the stats. |
| `weapon_ssg08` (starter scout, both sides) | Mosin PU: bolt, 5 rounds, 110 damage (one body shot through armour), cycle 1.5 | **stock SSG 08** (bolt, 10, 88 dmg, 1.25) | It stays a bolt-action scout (the S2 role), but the Mosin's 110 one-shot a body like the 14-point AWP unlock (115), leaving nothing to earn. No Mosin model was built (stock SSG 08 model). |
| `weapon_m4a1` (US unlock "M4A4") | M16A1: 20 rounds, 750 rpm, light recoil | **stock M4A4** (30, 33 dmg, 0.09) | A 20-round magazine is smaller than the FAMAS's 25 it upgrades from, and the AK-47 it mirrors holds 30. Stock model either way. |
| `weapon_m4a1_silencer` (US unlock "M4A1-S") | XM177E2: 31 damage, 0.075 cycle | **stock M4A1-S** (38 dmg, 20, 0.1) | The US pick must be a side-grade of the M4A4, not a 31-damage downgrade. |
| `weapon_ak47` (T unlock) | AK-47 / Type 56, 4 spare magazines | unchanged | Only the spare-magazine count (stock 3) is era; it now matches the M4A4's stock 4. |

The HUD, chat words and armory card already used the stock names (S2), and every sim (`test/mock.mjs` FIGHTW, `sim_balance`) already
assumed the stock Galil / FAMAS / SSG 08 / M4 numbers, so nothing in the script or the sims had to change: they now agree with what
the vdata gives. Still era: the M60 / RPD (SUPPORT), the M1911A1 / TT-33 pistols (the M1911 remodel), and the no-longer-issued M14,
M21, Ithaca and K-50M entries (harmless: nothing hands those classes out). `python tools/mv_weapons.py --check` + the write, 20 Dec:
0 problems, 9 entries edited, 6 stock (`out/addon/scripts/weapons.vdata`; the previous file is kept as `out/ov6/weapons_pre_integ.vdata`).
Generated only: no compile, nothing seen in CS2.

**Checked against the current game (final fix pass, 21 Dec 2026).** The base is a 25 Oct 2026 decompile; CS2's `game/csgo/pak01_dir.vpk` is
dated 17 Dec. A fresh decompile of its `scripts/weapons.vdata_c` (Source2Viewer-CLI) is identical to the base line for line (CR/LF aside;
copy in `out/ov6/fixfinal/vdata/`), so the "stock" entries are stock for the current build. Two things the stats table does not say:
this vdata counts reserve **in magazines** for the magazine weapons (`m_bReserveAmmoAsClips true`: AK-47 4, Galil / FAMAS / M4A4 4,
M4A1-S 3, AWP / SSG 08 / M249 / Negev 2) and in rounds for the Nova (25); the ammo crate (`src/28_crate.js`) works in whatever unit the
API returns and pays on 10 short or 20 % of the maximum (mock-tested in both units). And the balance sims treat each pair of rifles alike
(Galil = FAMAS 1.12, AK-47 = M4A4 1, one pistol curve), although the vdata makes them differ (Galil 35 rounds against FAMAS 25, AK 36
damage against M4A4 33, M4A1-S 20 + 3 magazines): the win rates rest on that symmetric model.

**Balance (sim_balance, 40 seeds x 32 players, two seed sets; simulated, the infantry fight is the mock's rate model).** T win rate of the
decided rounds, signed ticket difference T - CT (mean +- s.e.), bots-set helicopter life median:

| Build | bots, seeds 101 | bots, seeds 1001 | mixed, seeds 101 | mixed, seeds 1001 | heli life (bots) |
|---|---|---|---|---|---|
| before S2 | 70 % (54 +- 24) | 63 % (38 +- 25) | 65 % (90 +- 23) | 83 % (113 +- 23) | 65 / 61 s |
| S2, starters 1.2 on helicopters, AWP 3.5 | 55 % (29 +- 24) | 55 % (-8 +- 24) | 75 % (95 +- 20) | 75 % (98 +- 20) | 49 / 50 s |
| S2 first tuning: Galil / FAMAS 1.0, AWP 3 | 53 % (6 +- 26) | 50 % (7 +- 23) | 85 % (111 +- 19) | 63 % (31 +- 25) | 52 / 72 s |

The bots set moved to an even split on both seed sets (the old bot carbine / shotgun buyers carry rifles now); its helicopter life fell
with the starters at 1.2 against helicopters and came back with 1.0. The mixed set averages 74 % over the two seed sets before and after
(the open 65-78 % band; one set alone moves about 10 points by chance). A player earns about 36 points a round (kills 68 %, captures 16 %,
defences 7 %); about 30 % runs into the cap of 30 (there is little left to buy once the rifle or the AWP and the pouch are his). Per round
in the mixed set: 15-16 rifles, 7-8 AWPs, 2 pilot seats (the test's pilot drivers, topped up), 21 pouches.

**Review re-run (S2-A3, 19 Dec): four seed sets (101, 1001, 2001, 3001; 160 seeds a column), after the review fixes (bots buy the AWP by
the humans' rule).** Two seed sets were too few: one set of 40 seeds moves the mixed T win rate by up to 25 points by chance. T win rate
of decided rounds per set, then the mean of the four; bots-set helicopter life median per set, then the mean:

| Build | bots T win | mixed T win | heli life (bots), s |
|---|---|---|---|
| before S2 | 70 / 63 / 60 / 48: **60 %** | 65 / 83 / 73 / 88: **77 %** | 65 / 61 / 62 / 49: **59.3** |
| S2, AWP 3 on helicopters | 53 / 50 / 48 / 43: **49 %** | 85 / 60 / 57 / 78: **70 %** | 52 / 72 / 41 / 53: **54.5** |
| **S2 as built: AWP 2** | 57 / 63 / 48 / 45: **53 %** | 68 / 85 / 65 / 73: **73 %** | 66 / 57 / 62 / 54: **59.8** |

With the AWP at 2 against helicopters the helicopter life is back to the pre-S2 figure (59.8 against 59.3 s); the bots set stays near even
(53 %, it was 60 %) and the mixed set is 73 % on the mean, inside the open 65-78 % band, three sets of four inside it, set 1001 over (85 %).
That is what the sim shows, not that the band is met in play: the infantry fight is the mock's rate model, and the vdata (above) is not
yet stock. Logs: `out/ov6/s2r/bal_*.log` (AWP 3: `bal_after_*`, AWP 2: `bal_awp2_*`, before S2: `bal_before_*` + `out/ov6/s2/`).

**S3 (classes, 19 Dec 2026).** The pilot seat (12) now lasts until the PILOT's death or the round's end, and a flag capture gives it
free ("PILOT EARNED  !pilot"); in server mode the plugin's `LifeUnlocks` / `GrantOn` (the map sends `pilot` / `capture-pilot` in
`hello`). Class limits: SNIPER 5, SUPPORT 4, PILOT 3 a side (`CONFIG.GAME.CLASSES`). Balance after S3: see the tracker row and
"S3 balance" below.

**S3 balance** (`test/sim_balance.mjs 40 32`, the same 4 seed sets as S2, T win rate of decided rounds; `out/ov6/s3/bal_after_*`):

| Set | 101 | 1001 | 2001 | 3001 | mean | S2 final mean |
|---|---|---|---|---|---|---|
| bots | 57 % | 63 % | 48 % | 45 % | 53 % | 53 % (identical per set: S3 changes nothing a bot does) |
| mixed | 88 % | 80 % | 78 % | 75 % | 80 % | 73 % (68 / 85 / 65 / 73) |

Bots-set helicopter life median 66 / 57 / 62 / 54 s (mean 59.8 s, as S2). In the mixed set the human drivers buy the pilot seat 14 times a
round (S2: 2: it ends with a death now) and the AWP 12 times (S2: 8: five SNIPERs a side). Diagnosis on sets 101 and 2001 (mixed,
`out/ov6/s3/diag_*`): with S2's two snipers a side 65 / 80 %, with the pilot seat for the whole round 85 / 70 % (S3 as built 88 / 78 %,
S2 68 / 65 %): neither change alone explains the shift beyond the set-to-set noise (about +-7 points). Not tuned: the mixed set's T lean
is the long-standing open item (band 65-78 %, 2 of 4 sets in it after S3); the rate model has no stealing and no ammo crates, and
humans no longer carry the AT launcher (the drivers' `!at` now picks INFANTRY). A playtest should judge the five snipers.

**S3 review (R2), four more seed sets** (mixed only, 4001 / 5001 / 6001 / 7001, S3 after the review fixes against S2 final run on the
same seeds with the same mock; `out/ov6/s3r/bal`): S3 65 / 55 / 70 / 83 % (mean 68 %), S2 70 / 68 / 88 / 80 % (mean 77 %). Over all
eight sets: S3 mean 74 %, S2 mean 75 %: the first four sets' 80-against-73 was set-to-set noise, not an S3 shift, so nothing was tuned.
The mean is inside the 65-78 % band; single sets still spread 55-88 %. One real change the sets show: with no human AT launcher the T
airframes are lost less often (mixed, 40 rounds a set: 108-126 against S2's 155-161; AT kills of airframes 31-42 against 80-89) and the
mixed helicopter life median is 62-80 s (S2 50-54 s).

**S5 balance pass (20 Dec 2026).** Weapon-side changes: the AH-64's M230 does 36 a round (was 24: less than the Mi-8TV's 7.62 mm PK at
32; 36 at 0.1 s is the PK's damage a second), and the SSG 08 and AWP now count together against SNIPER 5 (each kit's own limit of 5 had
allowed ten sniper rifles a side). Points, prices, the cap, the classes and their limits are unchanged. The mixed set's lean came mostly
from the test's drivers (buy lists by slot parity, the crew firing the CT howitzer every 9 s instead of when loaded), not from the
loadouts. Four seed sets, T win of decided rounds (`out/ov6/bal/fix_r1/steps.md`):

| Set | 101 | 1001 | 2001 | 3001 | pooled | ticket diff T - CT |
|---|---|---|---|---|---|---|
| bots, before (mv-1.3) | 58 % | 62 % | 48 % | 45 % | 53 % | +6 +- 12 |
| bots, S5 | 55 % | 40 % | 42 % | 58 % | 49 % | -19 +- 13 |
| mixed, before (mv-1.3) | 88 % | 75 % | 78 % | 72 % | 78 % | +98 +- 10 |
| mixed, S5 | 60 % | 38 % | 50 % | 42 % | 48 % | -8 +- 12 |
Airframe-life median: bots T 81 / CT 95 s, mixed T 125 / CT 90 s (before: 70 / 53 and 110 / 53). Simulated only.
(S5 round 2, 20 Dec, `out/ov6/bal/fix_r2/steps.md`) Weapon-side: the AI Mi-8TV pilot now fires the A-12.7 nose gun the airframe already
had (as the AI AH-64 pilot fires his chin gun); no weapon number changed. The mixed set's human helicopter gunners aim from their sight
now (the door PK had been aimed about 120 u wide), with an aim error that puts them at the AI gunner's kill rate. 8 seed sets x 40
(101-3001 above and 4001-7001): bots 45 % (-29 +- 9) -> 50 % (+0 +- 9), target sets 48 / 45 / 48 / 58 %; mixed 50 % -> 59 % (+38 +- 8),
target sets 60 / 52 / 65 / 70 %. The mixed lean is flag B's place (layout), not a loadout: see SCRIPT.md "S5 round 2".
(S5 round 3, 20 Dec, `out/ov6/bal/fix_r3/steps.md`) Weapon-side: the AH-64 has 120 hp (was 100), so the RPG-7's 45 a hit is 38 % of it
rather than 45 %; the AI AH-64 goes home at 60. No weapon number changed. With flag B's per-side capture time (SCRIPT.md "S5 round 3"; removed again in the integration pass, B moving to the centre):
target sets bots 52 / 50 / 45 / 58 % = 51 % (-13 +- 13), mixed 50 / 58 / 45 / 40 % = 48 % (-8 +- 12); mixed airframes lost a round
T 2.1 / CT 2.7 (was 1.9 / 3.9).
(Integration balance round 2, 21 Dec, `out/ov6/integ/bal2/steps.md`) the AH-64 has 125 hp: the RPG-7's 45 is 36 % of it; the AI AH-64
goes home at 50. No weapon number changed.
Stock in every sim, and since the integration pass stock in the vdata too (S2-A1 above).

## Is there a buy zone?

**No, and there is no buy menu on purpose.** The map has no `func_buyzone`. CS2 makes buy zones round the spawn points of a map
that has none, which is why the script has always closed buying three ways: `mv_params` (info_map_parameters) is built with
`buying 3` (nobody), and the script sets `mp_buytime 0`, `mp_startmoney 0`, `mp_maxmoney 0`, `mp_afterroundmoney 0` and both cash
award cvars to 0 (CONFIG.CVARS). A buy menu would sell 2020s rifles for dollars, which is the opposite of what the finding asks.

Weapons come from the script instead: a free **era kit** at every deploy, and **requisition points** earned in the fight that unlock
**optional upgrades** at the arms racks (E / F on `mv_kit_*`) or by chat (`!armory`).

## What the repo can make (research, 13 Nov 2026)

- `tools/weapons/` (the mg_trenchwarfare builder) rigs a new mesh onto a **stock weapon skeleton** so the stock first-person and
  third-person animations drive it, and `scripts/weapons.vdata` points the stock weapon class at the new model and sets its stats.
  One weapon class = one model for both teams (vdata has no per-team key), so each era weapon needs its own class.
- It needs the stock weapon's ModelDoc export (Source 2 Viewer dev build, "Decompile & Export", a GUI step). On disk
  (`C:\source2\projects\trenchwarfare\stock`): **SSG 08, AWP, SCAR-20, G3SG1, Glock-18, P2000** only. No rifle, MG, SMG or shotgun
  skeleton is exported, so the M16, AK, M60, RPD, XM177, K-50M and Ithaca cannot be remodelled until skink52 exports those six
  (`weapon_rif_m4a1`, `weapon_rif_ak47`, `weapon_mach_m249`, `weapon_mach_negev`, `weapon_rif_m4a1_silencer`, `weapon_shot_nova`).
- Meshes on disk: the Colt M1911 (Ole Gunnar Isager, CC BY 4.0, built and **verified in game** in mg_trenchwarfare on the P2000
  skeleton), and the Bad Company 2 Vietnam pack (GMod Workshop 740797619, a game rip, private build only) already converted as props:
  AK-47, M14, M60, M79, RPG-7 (`out/addon/models/mv/ext/w_*`). The Objaverse index (`C:\source1\gmod_assets\trenchwarfare\weapons\
  objaverse_index`) lists CC models of every weapon here (M16 243 hits, SKS, M14, M60, RPD, RPG-7, M79, TT-33, SVD, Mosin, Ithaca,
  CAR-15, claymore); none is downloaded. Downloads need skink52's yes (they are the next step for the AAA pass, see "Next").
- The full stock `weapons.vdata` (decompiled 25 Oct 2026) is at `C:\source2\projects\trenchwarfare\weapons.vdata`; mg_trenchwarfare
  ships an edited copy. The map addon's own `scripts/weapons.vdata` overrides the stock entries for this map; a server's own vdata
  addon would win over it (cs2-gotchas).

So every weapon gets **era stats and an era name now** (vdata + script), the stock model where nothing better exists yet, and a
remodel where both a mesh and a skeleton exist: the M1911 and the M14 this batch.

## Starting kits (history: superseded by S2)

> **History (batch G / overhaul 4), superseded by "Overhaul 6 (S2)" at the top (review S2-A7, 19 Dec 2026).** The kits, prices and REQ
> rates in this section are the old ones (M16A1 / AK-47 rifleman, marksman SKS / M14, shotgun, frag pouch 20, kill 10 REQ). The current
> loadouts, points and unlock prices are only in the S2 section. Kept for the record and for the `script=` runs of old builds.

Class commands `!rifle` `!mg` `!at` `!marksman` (also E at an arms rack). Limits as before: MG and AT 1 in 4 of the team, marksman
1 in 6. Pistol for everyone.

| Kit | US (CT) | Class | NVA (T) | Class | Route |
|---|---|---|---|---|---|
| Rifleman | **M16A1**, 20-rd mags, 750 rpm | `weapon_m4a1` | **AK-47 / Type 56**, 30 rd, 600 rpm | `weapon_ak47` | vdata stats; stock models (CS2's AK-47 is the period rifle already; the M4A4 stands in for the M16A1 until the m4a1 skeleton is exported) |
| Machine gunner | **M60**, 100-rd belt, 550 rpm, 7.62 NATO | `weapon_m249` | **RPD**, 100-rd drum, 700 rpm | `weapon_negev` | vdata stats; stock models (BC2 M60 mesh on disk, waits for the m249 skeleton) |
| Anti-tank / grenadier | **M79** 40 mm grenade launcher: lobbed (real 76 m/s, real gravity), 8 s reload, small blast, light on helicopters | script (Zeus as trigger) | **RPG-7**: flat, 25 s reload, big blast | script (Zeus as trigger) | the script's own projectile (CONFIG.AT + AT_TEAM); the Zeus is only the trigger, as before |
| Marksman | **M14**, semi-auto, 20 rd, iron sights (one 55 deg zoom, no scope) | `weapon_scar20` | **SKS**, semi-auto, 10 rd, iron sights | `weapon_galilar` | M14: **remodel** (BC2 mesh on the SCAR-20 skeleton); SKS: vdata, stock Galil model (no SKS mesh on disk) |
| Pistol | **M1911A1**, 7 rd, .45 | `weapon_hkp2000` | **TT-33**, 8 rd, no burst | `weapon_glock` | M1911: **remodel** (the Colt, rebuilt at `models/weapons/mv/m1911/`); TT-33: vdata, stock Glock model |

**Overhaul 2:** pilots (role `air`) carry a better side arm instead of the era pistol, so a downed pilot stands a chance (playtest
feedback): US **Five-SeveN** (`weapon_fiveseven`), PAVN **Tec-9** (`weapon_tec9`), stock models and stats (`CONFIG.PILOT_PISTOL`,
`05_cfg_game2.js`; no era remodel, an anachronism asked for by name). Everyone may carry one **medi-shot** (`weapon_healthshot`): from the
aid crate at a flag his side holds (one every 60 s). Overhaul 4: everyone deploys with one and the crate refills it; no capture gift. It is kept through seats like the grenades.

The marksman kit was the scoped SVD / M21 (flag crates only); scoped rifles are now earned (below) and the starting marksman carries
the iron-sighted service rifle of the period, at any rack.

## Earned upgrades (history: superseded by S2)

> **History (batch G / overhaul 4), superseded by "Overhaul 6 (S2)" at the top (review S2-A7, 19 Dec 2026).** The kits, prices and REQ
> rates in this section are the old ones (M16A1 / AK-47 rifleman, marksman SKS / M14, shotgun, frag pouch 20, kill 10 REQ). The current
> loadouts, points and unlock prices are only in the S2 section. Kept for the record and for the `script=` runs of old builds.

Requisition points (**REQ**, "armory points" on screen) are earned in the fight. Overhaul 4: they are not on the HUD; the armory card
title shows them, a rack prompts "F  ARMORY" only while an upgrade is affordable, and a toast "UPGRADE READY - F AT RACK" comes once per
upgrade per round. `!req` prints the count. Spending is optional.

Overhaul 6 (S1): with the MonsoonMode plugin on the server, a human's points and unlocks live in the plugin (an account per SteamID,
kept through a reconnect in any slot; the earn rates and costs below are the map's unless the plugin's config sets its own `Rates` /
`Costs`, higher or lower: the plugin sends its prices to the map, which shows and checks them for humans); the script mirrors them. Bots' points stay in the script. Without the plugin, everything below is the script's, as before.

| Earned for | REQ |
|---|---|
| a kill (any weapon, artillery and helicopter guns included) | 10 |
| an assist (30+ damage to a man someone else killed within 10 s) | 5 |
| a capture (every man of the side in the circle when it flips) | 15 |
| killing an enemy who carries an upgrade (bounty) | +5 |
| an enemy helicopter destroyed (the credited player) | 25 |
| an enemy gun knocked out, a fire-mission assist, a gun repaired | 10 / 5 / 5 |

| Unlock (`!armory <id>`) | US | NVA | REQ | Team limit |
|---|---|---|---|---|
| `grenades`: frag pouch (a frag and a smoke at every deploy; CS2 allows one of each) | M26 + M18 smoke | RGD-5 + RDG-2 smoke | 20 | none |
| `shotgun` | **Ithaca 37**, 5 rd, slam-fire | **Ithaca 37** (captured) | 30 | 1 in 6 |
| `carbine` | **XM177E2** (CAR-15), 20 rd, short | **K-50M** SMG, 35 rd, 900 rpm | 35 | 1 in 5 |
| `sniper` | **M21** (accurised M14, semi-auto, scope) | **Mosin-Nagant M91/30 PU**, bolt, scope | 45 | 1 in 8 |
| `claymore` | M18A1 claymore | DH-10 | 25 | not in this batch (see "Next") |

Classes: Ithaca `weapon_nova` (both sides: one class = one model, and a captured US shotgun is right), XM177 `weapon_m4a1_silencer`
(its long moderator reads as the XM177's flash hider), K-50M `weapon_mac10`, M21 `weapon_g3sg1` (**remodel**: the BC2 M14 mesh with a
centred, all-blued period scope on the G3SG1 skeleton, whose semi-auto animations fit), Mosin PU `weapon_ssg08` (vdata on the stock SSG 08
model; the SSG 08 skeleton is exported, so it is the next remodel once a Mosin mesh is chosen). The M21 (semi, two body shots) against
the Mosin (bolt, one body shot) is the period's real asymmetry; the price and the 1-in-8 limit are the same.

How it plays:
- **Unlocks last the round.** A bought upgrade is yours until the round ends, through deaths and respawns. A primary upgrade is a kit:
  it joins your kit cycle at the racks and `!sniper` / `!carbine` / `!shotgun` pick it. The frag pouch is added to every deploy.
- **Where:** at an arms rack or a held flag crate press **F** (inspect) to open the armory card, F again for the next item, **E** to
  requisition it (or to take an upgrade you already own). `!armory` shows the card and the list in chat anywhere; `!armory <id>` buys from anywhere and the weapon is issued at
  the next rack or deploy (as a kit asked for in the field). `!req` shows your points.
- **No runaway snowball:** a balance cap (100), points do not multiply with a streak, the side 60+ tickets behind earns x1.3, a man
  with an upgrade is worth +5 to the enemy, team limits per upgrade, and at a new round the unlocks go and only 30 REQ carry over.
- **Bots** earn the same and, on deploying with enough REQ, buy one thing for their slot: most take the frag pouch or the carbine,
  one in four the shotgun, and at most one bot per side the sniper rifle (CS2 bots camp with scoped rifles). AI pilots, gunners and
  crews never buy.
- **Survives:** death (kept), team switch (unlocks are side-neutral: the same unlock gives the other side's weapon), round (unlocks
  cleared, 30 REQ carried), disconnect (kept by player name for 15 min and given back on rejoin; the round rule applies if a round
  ended meanwhile), script reload (carried like the kit preference).

## Stats (vdata, `tools/mv_weapons.py`)

> **In line with S2 since the integration pass (20 Dec 2026, S2-A1):** the SKS (`weapon_galilar`), M16A1 (`weapon_m4a1`), XM177E2
> (`weapon_m4a1_silencer`) and Mosin PU (`weapon_ssg08`) rows are gone; those classes are stock (see the S2 section for the reasons).

Stock entries edited, everything else stock (25 Oct 2026 decompile). Damage is per bullet before armour; rpm = 60 / cycle.

| Weapon | Class | Dmg | Mag / spare | Cycle (rpm) | Auto | Zoom | Notes |
|---|---|---|---|---|---|---|---|
| AK-47 | ak47 | 36 | 30 / 4 | 0.10 (600) | yes | - | stock handling (T unlock) |
| Galil AR, FAMAS, SSG 08, M4A4, M4A1-S, AWP | galilar, famas, ssg08, m4a1, m4a1_silencer, awp | stock | stock | stock | stock | stock | the S2 loadout; `--check` proves them untouched |
| M60 | m249 | 35 | 100 / 2 | 0.10 (600) | yes | - | armour ratio 1.7, speed 190 |
| RPD | negev | 33 | 100 / 2 | 0.086 (700) | yes | - | speed 190 (light MG) |
| M14 | scar20 | 52 | 20 / 4 | 0.15 | no | 1 x 55 deg, no overlay | two body shots |
| M1911A1 | hkp2000 | 40 | 7 / 5 | 0.20 | no | - | |
| TT-33 | glock | 34 | 8 / 5 | 0.17 | no | - | burst off, penetration 1.5 |
| Ithaca 37 | nova | 24 x 9 | 5 / 25 | 0.75 | no | - | |
| K-50M | mac10 | 30 | 35 / 4 | 0.067 (900) | yes | - | range 4000 |
| M21 | g3sg1 | 85 | 20 / 3 | 0.35 | no | 2 (30 / 12) | two body shots, a head shot kills |

Script side (CONFIG): `KITS` (names, classes, limits), `PISTOL`, `AT` + `AT_TEAM` (M79 / RPG-7), `REQ` (earning, prices, cap, carry,
catch-up, ledger time), `UNLOCKS` (the table above), `BOT_BUY`, `BULLET_VS_HELI` (new classes).

How the files are made (all in `tools/`, run from there): `mv_weapon_glb.py` (converted prop SMD -> GLB in the stock skeleton's
weapon_offset space), the repo's `tools/weapons/build_weapon.py` with `weapons_mv/<name>.json` (WW1_STOCK = the stock export folder;
output `out/weapons/build/`, copied into `out/addon/models/weapons/mv/` and `materials/models/weapons/mv/`), `tools/weapons/compare.py
built` for the side / first-person renders (`out/weapons/<name>_compare.png`), then `mv_weapons.py` for the vdata (it names a model only
once it is in the addon).

## Assets this batch

| Weapon | Route | Source | Status |
|---|---|---|---|
| M1911A1 | remodel, P2000 skeleton | Colt M1911 by Ole Gunnar Isager (Sketchfab, CC BY 4.0), the mg_trenchwarfare build config with the monsoon path | see FIX_PT1_G.md G7 |
| M14 | remodel, SCAR-20 skeleton | Bad Company 2 Vietnam pack M14 (GMod Workshop 740797619, rip: private build only, ASSETS.md) via `tools/mv_weapon_glb.py` (SMD -> GLB) | see FIX_PT1_G.md G7 |
| M21 | remodel, G3SG1 skeleton | the same M14 mesh + `scope2.py` axis-style scope; all-blued (the axis style has no brass faces; `materials/models/weapons/ww1/scope/brass.vmat` here is a blued copy of `scope.vmat` in case a later style does) | see FIX_PT1_G.md G7 |
| every other weapon | vdata stats, stock model | - | `scripts/weapons.vdata` |

## Next (not this batch)

1. skink52: Source 2 Viewer (dev build) "Decompile & Export" of `weapon_rif_m4a1`, `weapon_rif_ak47`, `weapon_mach_m249`,
   `weapon_mach_negev`, `weapon_rif_m4a1_silencer`, `weapon_shot_nova`, `weapon_smg_mac10`, `weapon_rif_galilar` into
   `C:\source2\projects\trenchwarfare\stock` (the builder's `WW1_STOCK`).
2. Meshes: the BC2 M60 / AK-47 are on disk; M16A1, SKS, RPD, TT-33, Mosin PU, Ithaca, XM177, K-50M need sources (Objaverse CC
   candidates, or GMod 108432322 "Black Ops M16A1/M16A2", 2377172653 "RS2 Vietnam Rifles" from the catalog). Each download needs
   skink52's yes.
3. The M79 and RPG-7 in the hand: the Zeus is the trigger for both sides (one class = one model). A launcher model needs a second
   trigger class (e.g. `weapon_sawedoff` with 1 round and no pellet damage) per side.
4. Claymore / DH-10: placed with a thrown decoy (OnGrenadeBounce), a pooled prop `mv_claymore_1..8` (needs a model and a map
   regeneration), the script's own directional blast. Designed, not built.
