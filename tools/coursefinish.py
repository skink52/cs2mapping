"""Course maps: the end teleporter kills and scores, the first finisher starts a countdown, and everyone gets a knife on every spawn.

  python coursefinish.py <addon content folder> <end trigger> [--drop ENT ...] [--scores 100,80,...] [--last 10] [--countdown 60] [--dry-run]

<end trigger> is a targetname or #<element> as tools/mapdigest.py prints it (#606). Its old outputs are replaced by
OnStartTouch -> <addon>_io_script RunScriptInput Finish; a trigger_teleport loses its destination (nobody is sent anywhere), and an
unnamed trigger is named port_course_end so a rerun can name it. Outputs anywhere that Enable / Disable / Toggle it are removed, so
it is on all round. --drop clears every output of the named entities (the old winners' button, say). The io script
(maps/scripts/<addon>_io.js) gets the section in coursefinish.js; a map with no io script gets a new one and a point_script.
The section, from the script: each finisher is slain (world kill, no -1) and scores FINISH_SCORES[place] (then --last for everyone
after); the first one starts --countdown seconds, after which everyone still alive is slain. Knife: given one tick after
OnPlayerReset and in sweeps 0.5 / 2 / 5 s after round start, for players who spawned before the script was active (first round).
Written for mg_balistic_course and mg_circle_course (skink52, 14 Dec 2026): their CS:GO finish (a winner's room with a Negev, a kill
room for the rest) did not work in CS2. Backs up the map (mapbackup) and the script (.bak_<stamp>) before writing. Close Hammer first.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmapedit as V

HERE = os.path.dirname(os.path.abspath(__file__))
SECTION_START = '// ---------------------------------------------------------------- course finish (tools/coursefinish.py)'
SECTION_END = '// ---------------------------------------------------------------- end of course finish'
END_NAME = 'port_course_end'
SWITCH = ('enable', 'disable', 'toggle')
TYPES = ('CSPlayerPawn', 'CSPlayerController', 'CSGearSlot', 'CSDamageFlags', 'Entity')
THINK_LOOP = '''// ---------------------------------------------------------------- shared think loop
/** @type {(() => boolean)[]} each returns true while it still needs ticks */
const THINKERS = [];
let thinking = false;
function wakeThink() { if (!thinking) { thinking = true; Instance.SetNextThink(Instance.GetGameTime()); } }
Instance.SetThink(() => {
    let active = false;
    for (const t of THINKERS) if (t()) active = true;
    if (active) Instance.SetNextThink(Instance.GetGameTime()); else thinking = false;
});
'''


def find(m, sel):
    """targetname or #<element index> -> element index"""
    if sel.startswith('#'):
        i = int(sel[1:])
        if i < len(m.E) and m.type(i) == b'CMapEntity': return i
        raise SystemExit('%s is not an entity in this map' % sel)
    hits = [e for e in m.entities() if m.name(e) == sel]
    if len(hits) != 1: raise SystemExit('%d entities named %s (need exactly 1)' % (len(hits), sel))
    return hits[0]


def clear_outputs(m, e):
    conns = V.dmx.geta(m.E[e], b'connectionsData')
    if not conns: return []
    old = [m.conn_tuple(m.E[c]) for c in conns[2]]
    conns[2][:] = []
    return old


def section(scores, last, countdown):
    with open(os.path.join(HERE, 'coursefinish.js'), encoding='utf-8') as f: js = f.read()
    return (js.replace('__SCORES__', json.dumps(scores)).replace('__SCORE_LAST__', str(last))
              .replace('__COUNTDOWN__', str(countdown))).rstrip() + '\n'


def script_text(old, addon, script, sec):
    """-> the io script with the course-finish section added or replaced"""
    if old is None:
        head = ('import { Instance, Console, %s } from "cs_script/point_script";\n\n' % ', '.join(TYPES) +
                '// %s: CS2 replacements for CS:GO entity behaviour that no longer works.\n' % addon +
                '// Everything here is driven by `%s` -> RunScriptInput <input name>, with the activator passed through.\n//\n' % script +
                '//   Finish      the end teleporter: slay + score, the first finisher starts the countdown (course finish below)\n'
                '//   (automatic) a knife for every player on every spawn\n\n')
        return head + THINK_LOOP + '\n' + sec
    if SECTION_START in old:
        a = old.index(SECTION_START); b = old.index(SECTION_END, a) + len(SECTION_END)
        js = old[:a] + sec.rstrip() + old[b:]
    else:
        if 'const THINKERS' not in old:
            raise SystemExit('the io script has no shared think loop (THINKERS): add the section by hand')
        js = old.rstrip() + '\n\n' + sec
    import jsapi
    js = jsapi.ensure_imports(js)
    m = jsapi.IMPORT.search(js)
    names = [x.strip() for x in m.group(1).split(',') if x.strip()]
    add = [t for t in TYPES if t not in names]
    if add:
        js = js[:m.start()] + 'import { %s } from "cs_script/point_script"' % ', '.join(names + add) + js[m.end():]
    return js


def run(content, end_sel, drop=(), scores=(100, 80, 65, 50, 40, 30, 25, 20, 15), last=10, countdown=60, dry=False):
    addon = os.path.basename(os.path.normpath(content))
    vmap = os.path.join(content, 'maps', addon + '.vmap')
    jsp = os.path.join(content, 'maps', 'scripts', addon + '_io.js')
    script = addon + '_io_script'
    m = V.Map(vmap); log = []
    end = find(m, end_sel)
    if not m.name(end):
        m.setp(end, 'targetname', END_NAME); log.append('end trigger #%d named %s' % (end, END_NAME))
    name = m.name(end)
    for o in clear_outputs(m, end): log.append('removed %s output %s' % (name, o))
    m.add_conn(end, 'OnStartTouch', script, 'RunScriptInput', 'Finish')
    log.append('%s OnStartTouch -> %s RunScriptInput Finish' % (name, script))
    if m.cls(end) == 'trigger_teleport' and m.P(end, 'target'):
        log.append('%s: destination %s removed' % (name, m.P(end, 'target'))); m.setp(end, 'target', '')
    if m.P(end, 'StartDisabled', '0') not in ('0', ''):
        m.setp(end, 'StartDisabled', '0'); log.append('%s starts enabled' % name)
    for e in m.entities():
        conns = V.dmx.geta(m.E[e], b'connectionsData')
        if not conns: continue
        keep = []
        for c in conns[2]:
            t = m.conn_tuple(m.E[c])
            if t[1] == name and t[2].lower() in SWITCH:
                log.append('removed %s %s -> %s.%s' % (m.name(e) or '#%d' % e, t[0], t[1], t[2]))
            else: keep.append(c)
        conns[2][:] = keep
    for sel in drop:
        d = find(m, sel)
        for o in clear_outputs(m, d): log.append('removed %s output %s' % (m.name(d) or sel, o))
    if not any(m.name(e) == script for e in m.by_class('point_script')):
        spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
        o = m.origin(spawn)
        m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
        log.append('added point_script %s (maps/scripts/%s_io.js)' % (script, addon))
    old = None
    if os.path.exists(jsp):
        with open(jsp, encoding='utf-8') as f: old = f.read()
    js = script_text(old, addon, script, section(list(scores), last, countdown))
    log.append('%s %s' % ('updated' if old else 'created', os.path.relpath(jsp, content)))
    if dry: return log
    import mapbackup, safepath
    b = mapbackup.Store().save(vmap, kind='before-coursefinish')
    log.append('map backup: %s' % (b['stamp'] if b else 'newest backup already has these bytes'))
    m.save(vmap)
    r = safepath.write_atomic(jsp, js.encode('utf-8'), backup='sibling')
    if r['backup']: log.append('script backup: %s' % os.path.basename(r['backup']))
    return log


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('content'); ap.add_argument('end')
    ap.add_argument('--drop', nargs='*', default=[])
    ap.add_argument('--scores', default='100,80,65,50,40,30,25,20,15')
    ap.add_argument('--last', type=int, default=10); ap.add_argument('--countdown', type=int, default=60)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    for line in run(a.content, a.end, a.drop, [int(x) for x in a.scores.split(',')], a.last, a.countdown, a.dry_run): print(line)
