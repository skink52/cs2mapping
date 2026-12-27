// ---------------------------------------------------------------- buying (1.6 rules: buy zone, buy time, 1.6 prices)
// CS2's own buy menu is switched off in the map (info_map_parameters "Nobody can buy"); everything is bought here.

// null when the player may buy now, otherwise the 1.6 message ('' = say nothing)
function canBuyNow(rec) {
  if (!rec.alive || !rec.map) return '';
  if (!rec.inBuy) return '';
  if (isWarmup()) return null;
  if (round.frozen || round.freezeEnd === null) return null;
  if (now() - round.freezeEnd > CONFIG.BUY_TIME) return Math.round(CONFIG.BUY_TIME) + ' seconds have passed.\nYou can\'t buy anything now!';
  return null;
}

// CS2 weapon -> 1.6 id (by its weapon data name, then its class name)
function weaponId(w) {
  if (!w) return null;
  if (gunAs.has(w)) return gunAs.get(w);
  let n = '';
  try { n = w.GetData().GetName(); } catch (err) { /* ignore */ }
  if (BY_CLASS[n]) return BY_CLASS[n];
  try { n = w.GetClassName(); } catch (err) { n = ''; }
  return BY_CLASS[n] || null;
}

// ---- spare ammo. 1.6 counts rounds; CS2's GetReserveAmmo / SetReserveAmmo count MAGAZINES for most guns (weapons.vdata m_bReserveAmmoAsClips; seen in game 27 Dec 2026: a Glock written with 40
// had 3, CS2's most, and was sold more for ever). Everything here speaks rounds; these three are the only ones that touch CS2's number. The script API does not tell which way a gun counts, but its
// data do: the most it holds is 2 to 4 for magazines, always under the magazine's size, and 32 for the shotguns that count shells. A gun whose data say otherwise shows it when it is written to
const spareOf = new WeakMap();     // weapon -> { mag: rounds of one of CS2's units, max: the most units CS2 holds }
function spareUnit(w) {
  let u = spareOf.get(w);
  if (!u) {
    let clip = 0, max = 0;
    try { const d = w.GetData(); clip = d.GetMaxClipAmmo(); max = d.GetMaxReserveAmmo(); } catch (err) { /* ignore */ }
    u = { mag: clip > 1 && max > 0 && max < clip ? clip : 1, max: max > 0 ? max : Infinity, clip }; spareOf.set(w, u);
  }
  return u;
}
/** rounds of spare ammo on this gun */
function getSpare(w) { const n = w.GetReserveAmmo(); return n > 0 ? n * spareUnit(w).mag : n; }
/** the most rounds of 1.6's limit it can hold: whole magazines, no more than CS2 lets it have */
function maxSpare(w, limit) { const u = spareUnit(w); return Math.min(Math.ceil(limit / u.mag), u.max) * u.mag; }
/** spare ammo to so many rounds, rounded up to whole magazines. Returns what the gun really has afterwards */
function setSpare(w, rounds) {
  const u = spareUnit(w), units = Math.min(Math.ceil(Math.max(0, rounds) / u.mag), u.max); w.SetReserveAmmo(units);
  const got = w.GetReserveAmmo();
  if (u.mag === 1 && u.clip > 1 && got < units && got < u.clip) {      // (cut to a handful: it does count magazines, whatever its data say)
    u.mag = u.clip; u.max = got; w.SetReserveAmmo(Math.min(Math.ceil(rounds / u.mag), u.max));
  }
  return getSpare(w);
}

function inventory(rec, pawn) {
  const prim = pawn.FindWeaponBySlot(CSGearSlot.RIFLE), sec = pawn.FindWeaponBySlot(CSGearSlot.PISTOL);
  const pid = weaponId(prim), sid = weaponId(sec);
  const ammoOf = (w, id) => (w && id && WEAPONS[id].ammo ? { reserve: getSpare(w), max: maxSpare(w, AMMO[WEAPONS[id].ammo].max), mag: spareUnit(w).mag, type: WEAPONS[id].ammo, w } : null);
  const has = (cls) => !!pawn.FindWeapon(cls);
  return {
    team: rec.team, money: rec.money, primary: pid, secondary: sid,
    armor: pawn.GetArmor(), helmet: pawn.HasHelmet(), defuser: pawn.HasDefuser(),
    nades: { hegrenade: has('weapon_hegrenade') ? 1 : 0, flashbang: has('weapon_flashbang') ? Math.max(1, rec.flashes) : 0, smokegrenade: has('weapon_smokegrenade') ? 1 : 0 },
    primaryAmmo: ammoOf(prim, pid), secondaryAmmo: ammoOf(sec, sid), primW: prim, secW: sec,
  };
}

function spend(rec, amount) {
  const c = controllerOf(rec.slot);
  if (!c || amount === 0) return;
  c.AddMoneySpendableNow(-amount);
  rec.money -= amount;
  showDelta(rec, -amount);
}
function showDelta(rec, d) {
  const t = now();
  rec.delta = t < rec.deltaUntil ? rec.delta + d : d;
  rec.deltaUntil = t + 2.5;
  rec.moneyHot = t + 1;
}

// buy one item (1.6 id, or ammo_primary / ammo_secondary). Returns true when something was bought.
function buy(rec, item, quiet) {
  const pawn = pawnOf(rec.slot);
  if (!pawn || !rec.alive) return false;
  const why = canBuyNow(rec);
  if (why !== null) { if (why && !quiet) message(rec, why, 3); return false; }
  const inv = inventory(rec, pawn);
  // a gun that CS2 hasn't handed over yet (or whose ammo is still to be set): ammo for it waits until it is there, because only the gun itself says what a magazine is and how many it holds
  for (const f of rec.ammoFix) {
    if (f.slot === 'primary' || f.slot === 'secondary') {
      inv[f.slot] = f.id;
      if (item === 'ammo_' + f.slot) { f.then = true; return true; }
    }
  }
  const plan = planPurchase(inv, item, CONFIG.AMMO_FILL);
  if (!plan.ok) { if (!quiet) message(rec, plan.msg, 3); return false; }
  if (plan.ammo) {
    // ammo: one pack per buy in 1.6 (the , and . keys); one click here fills up (CONFIG.AMMO_FILL). He pays for what the gun really took
    const a = plan.ammo === 'primary' ? inv.primaryAmmo : inv.secondaryAmmo, had = a.w.GetReserveAmmo(), added = setSpare(a.w, a.reserve + plan.rounds) - a.reserve;
    if (spareUnit(a.w).mag !== a.mag) { a.w.SetReserveAmmo(had); return buy(rec, item, quiet); }      // (only the writing showed that it counts magazines: once more, with the right numbers)
    if (added <= 0) { setSpare(a.w, a.reserve); if (!quiet) message(rec, 'You cannot carry any more ammo', 3); return false; }
    spend(rec, Math.min(plan.price, ammoPrice(a.type, added)));
    playTo(rec, 'ammo');
    rec.bought.push(item);
    return true;
  }
  if (plan.armor) {
    pawn.SetArmor(plan.armor);
    if (plan.helmet) pawn.SetHasHelmet(true);
    if (plan.msg) message(rec, plan.msg, 3);
    spend(rec, plan.price);
    playTo(rec, 'kevlar');
  } else if (plan.helmet) {
    pawn.SetHasHelmet(true);
    spend(rec, plan.price);
    playTo(rec, 'kevlar');
  } else if (plan.defuser) {
    pawn.SetHasDefuser(true);
    spend(rec, plan.price);
    playTo(rec, 'gunpickup');
  } else if (plan.give) {
    const w = WEAPONS[plan.give];
    if (plan.drop) {
      const old = plan.drop === 'primary' ? inv.primW : inv.secW;
      if (old) guard('drop', () => pawn.DropWeapon(old));
    }
    pawn.GiveNamedItem(w.cls, w.slot !== 'grenade');
    if (plan.give === 'flashbang') rec.flashes = inv.nades.flashbang + 1;
    // 1.6: a bought gun comes with one magazine and no spare ammo (buy ammo separately)
    if ((w.slot === 'primary' || w.slot === 'secondary') && !CONFIG.SPARE_AMMO_ON_BUY) {
      rec.ammoFix = rec.ammoFix.filter((f) => f.slot !== w.slot);
      const got = gunOf(pawn, w.slot, plan.give);
      if (got && got !== inv.primW && got !== inv.secW) as16(got, plan.give, 0);
      else rec.ammoFix.push({ id: plan.give, slot: w.slot, reserve: 0, until: now() + 1, not: w.slot === 'primary' ? inv.primW : inv.secW });
    }
    spend(rec, plan.price);
    playTo(rec, 'gunpickup');
  }
  rec.bought.push(item);
  return true;
}

// The gun he holds in a slot, if it plays this 1.6 weapon. By the slot, not by the class that was asked for: CS2 gives the gun of the player's own loadout when he swapped it there
// (M4A4 for the M4A1-S, MP7 for the MP5, R8 for the Deagle, CZ75 for the P250, P2000 for the USP), a moment after GiveNamedItem. BY_CLASS says which 1.6 weapon each of them is.
function gunOf(pawn, slot, id) {
  const w = pawn.FindWeaponBySlot(slot === 'primary' ? CSGearSlot.RIFLE : CSGearSlot.PISTOL);
  if (!w) return undefined;
  if (weaponId(w) === id) return w;
  let name = ''; try { name = w.GetData().GetName(); } catch (err) { /* ignore */ }
  if (id !== 'fiveseven' || name !== 'weapon_cz75a') return undefined;      // (BY_CLASS has the CZ75 as the P228; the one that came for a Five-SeveN is one)
  gunAs.set(w, id); return w;
}
const gunAs = new WeakMap();      // weapon -> the 1.6 weapon it stands for, where its class says another one
// spare ammo as in 1.6; a swapped gun also gets the 1.6 magazine (an R8 holds 8, the Deagle 7)
function as16(w, id, reserve) {
  if (reserve >= 0) setSpare(w, reserve);
  let name = ''; try { name = w.GetData().GetName(); } catch (err) { /* ignore */ }
  if (name && name !== WEAPONS[id].cls && WEAPONS[id].clip) w.SetClipAmmo(WEAPONS[id].clip);
}
// the ammo a gun should have after it was given (applied once the gun exists)
function fixAmmo(rec, pawn) {
  if (!rec.ammoFix.length) return;
  const t = now(), then = [];
  rec.ammoFix = rec.ammoFix.filter((f) => {
    if (t > f.until) return false;
    const w = gunOf(pawn, f.slot, f.id);
    if (!w || w === f.not) return true;
    as16(w, f.id, f.reserve); if (f.then) then.push('ammo_' + f.slot);
    if (f.id === 'usp') { try { rec.p2000 = w.GetData().GetName() === 'weapon_hkp2000'; } catch (err) { /* ignore */ } }
    return false;
  });
  for (const item of then) buy(rec, item, true);      // (ammo that was bought before the gun was there)
}

// the previous round's purchases again (1.6 "rebuy")
function rebuy(rec) {
  const list = rec.lastBuys.slice(), why = canBuyNow(rec);
  if (list.length && why !== null) { message(rec, why || 'You are not in a buy zone', 3); return; }
  let any = false;
  for (const it of list) if (buy(rec, it, true)) any = true;
  if (any) return;
  const pawn = pawnOf(rec.slot), inv = pawn && list.length ? inventory(rec, pawn) : null;
  message(rec, inv && list.some((it) => /insufficient/.test(planPurchase(inv, it, CONFIG.AMMO_FILL).msg || '')) ? 'You have insufficient funds!' : 'Nothing to re-buy', 2);
}

// "!buy ak47", "!ak47", "!vesthelm": the 1.6 console buy names
function buyByName(rec, name) {
  const id = Object.hasOwn(BUY_ALIASES, name) ? BUY_ALIASES[name] : Object.hasOwn(WEAPONS, name) ? name : null;
  if (!id || WEAPONS[id]?.slot === 'knife') return false;
  buy(rec, id);
  return true;
}
