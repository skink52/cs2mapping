// hooks.js: prints which of the two OnRoundStart callbacks ran (the test reads the line for each hooks= mode).
export default {
  check(api) { api.log(`hooks ran a=${api.cvar('fid_a') || 0} b=${api.cvar('fid_b') || 0}`); return []; },
};
