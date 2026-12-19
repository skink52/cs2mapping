// dup_input.js: firing "go" runs the first handler only.
const fails = [];
export default {
  setup(api) { for (let s = 0; s < api.players.length; s++) api.manual.add(s); },
  tick(api) { if (api.tick === 10) api.input('go'); },
  check(api) {
    if (api.cvar('fid_handler') !== 'first') fails.push(`"go" ran the ${api.cvar('fid_handler') || 'no'} handler, want the first`);
    return fails;
  },
};
