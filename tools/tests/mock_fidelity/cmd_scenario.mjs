// cmd.js: prints what the script read back (the test compares the default run with cmdnow).
export default {
  setup(api) { for (let s = 0; s < api.players.length; s++) api.manual.add(s); },
  check(api) { api.log(`cmd now=${api.cvar('fid_now')} later=${api.cvar('fid_later')} setconvar=${api.cvar('fid_setconvar')}`); return []; },
};
