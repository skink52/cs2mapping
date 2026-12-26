// ------------------------------------------------------------------ a guest on the map (made by another addon) who was knifed: input "guest_hurt" on this script, activator = the man, caller = the guest.
// His own script sees the knife; this one only does the kill, because tickets, assists and the feed are here. Whoever still lives 0.15 s later is killed by the guest's script: so at once.
// The first time in a round costs no ticket, after that it does (or it were a free way out of a lost fight). A map without a guest never gets this input
const guestSeen = new Map();      // slot -> how often in this round
function guestHurt(d) {
  const e = d.caller, pawn = live(d.activator); if (!pawn || !live(e) || e.GetClassName() !== "prop_dynamic") return;
  const n = String(e.GetEntityName()), s = slotOfPawn(pawn), p = players.get(s); if (!n || /^cf_/.test(n) || !p || !p.deployed || !isAlive(pawn)) return;
  const k = guestSeen.get(s) || 0, who = String(nameOf(botTaken.has(s) ? botTaken.get(s) : s)).slice(0, 24); guestSeen.set(s, k + 1); p.dmgBy.clear();
  p.noTicket = !k; scriptKill(pawn, undefined, "guest"); p.noTicket = false; bump("guestKills");
  feed(who + " hurt " + n.charAt(0).toUpperCase() + n.slice(1, 24) + ".", "n");
}
Instance.OnScriptInput("guest_hurt", (d) => { try { guestHurt(d); } catch (e) { logErr("guest_hurt", e); } });
mod({ name: "guest", reset() { guestSeen.clear(); }, leave(p, pawn, why) { if (why === "disconnect") guestSeen.delete(p.slot); } });
