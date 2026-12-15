"""Manual fit review of converted models, one at a time, before they are repackaged.

    python review.py catalog.json --slugs a,b,c            # queue these models
    python review.py catalog.json --batch 4                # or a batch's chosen models
    python review.py catalog.json --mode gmod              # or every chosen model converted in this mode (from its report)
    python review.py catalog.json --serve [--port 8765]    # the review page on http://127.0.0.1:8765 (local only)
    python review.py catalog.json --summary                # counts, and the models not yet reviewed
    python review.py catalog.json --check                  # exit 1 if a queued model has no verdict or is marked redo
    python review.py catalog.json --apply                  # write the verdicts into the catalog (see below)
    python review.py catalog.json --compare warp --serve   # old build against a trial rebuild (PM_TAG=warp), both posed by CS2
                                                           #   (--compare works with --summary / --check / --apply too)
    python review.py catalog.json --compare warp --import review_warp_<name>.json [--force]
                                                           # merge another reviewer's verdicts (compare_kit.py's export)
    python review.py catalog.json --compare warp --import-github 1 [--repo skink52/cs2mapping]
                                                           # the shared verdicts posted by the published review page (needs gh)

--compare <tag>: every chosen model with both <work>/compare/old/<slug>_cs2.png and compare/new/<slug>_cs2.png (cs2view.py run on the
current addon and on the trial's PM_OUT) is queued; its own queue and verdicts (review/compare_<tag>_*.json), its reports from
reports_<tag>/. A fifth verdict, keepold (old build better: keep it), and --apply records "rebuild": "<tag>" or "keep" per model,
which is what decides which models the trial's builds replace. Nothing is overwritten by the review itself.

The page shows the GMod reference picture next to the new bind pose, pose sheet, hands and first-person pictures, and takes one of
four verdicts (keys 1-4) plus a note:
    good      good fit
    redo      bad fit, redo the conversion
    usable    bad fit, but it comes from the model's type (cartoon, odd shape): usable as it is
    unusable  bad fit from the model's type: leave it out
Verdicts go to <work>/review/verdicts.json; the queue to <work>/review/queue.json. Re-converting a model doesn't clear its verdict,
but the page marks a verdict older than the model's report as stale.

--apply: unusable -> "chosen": false, "skip_reason": "review: unusable fit (<note>)"; usable -> "fit_note" (shown with the warnings);
good / redo -> "review" only. Every reviewed item gets "review": {"verdict", "note", "time"}.
Repackaging (the model library release) waits for --check to pass.
"""
import http.server
import json
import os
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch  # noqa: E402

VERDICTS = {
    'shadow': 'Shadow build best',     # the GMod-proportions build (gmod2cs2 mode "shadow"): button 1 from 16 Dec 2026 (skink52)
    'good': 'NEW build best',
    'redo': 'Bad fit - redo',
    'usable': 'Bad fit, model type - usable',
    'unusable': 'Bad fit, model type - unusable',
    'keepold': 'Old build better - keep old',
}
# problems a reviewer can tick (several per model): counted by --summary, so a common one gets a converter fix
TAGS = {
    'shoulder_out_L': 'left shoulder pulled out', 'shoulder_out_R': 'right shoulder pulled out',
    'limbs_spiky': 'limbs squished / spiky bits', 'neck': 'neck stretched or bulging', 'back': 'back caved or bulging',
    'arms_wrists': 'arms or wrists bend oddly', 'hands': 'hands / fingers wrong', 'feet': 'feet or legs odd',
    'see_through': 'see-through or missing parts', 'clipping': 'parts clip through the body',
    'jiggle_rest': 'swinging part sits wrong at rest', 'needs_jiggle': 'something else should swing (hair, cape, strap)',
}
PICS = (('source', 'GMod reference'), ('cs2', 'New: posed by CS2'), ('bind', 'New: bind pose'), ('poses', 'New: pose sheet'), ('hands', 'New: hands'), ('fp', 'New: first person'))


def load(path, default):
    try:
        return json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        return default


def save(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def items_of(cat):
    return cat if isinstance(cat, list) else cat['items']


def main():
    a = sys.argv[1:]
    if not a or a[0].startswith('-'):
        print(__doc__); sys.exit(2)
    cat_path = a[0]
    cat = json.load(open(cat_path, encoding='utf-8'))
    work = fetch.paths(cat)['work']
    rdir = os.path.join(work, 'review'); os.makedirs(rdir, exist_ok=True)
    def opt(name):
        return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None

    tag = opt('--compare')
    pre = 'compare_%s_' % tag if tag else ''
    qpath, vpath = os.path.join(rdir, pre + 'queue.json'), os.path.join(rdir, pre + 'verdicts.json')
    reports = 'reports_' + tag if tag else 'reports'
    queue, verdicts = load(qpath, []), load(vpath, {})
    chosen = [it for it in items_of(cat) if it.get('chosen') and it.get('slug')]
    if tag:                      # every model with both pictures drawn
        cdir = os.path.join(work, 'compare')
        have = [it['slug'] for it in chosen if all(os.path.exists(os.path.join(cdir, w, it['slug'] + '_cs2.png')) for w in ('old', 'new'))]
        new = [s for s in have if s not in queue]
        if new: queue += new; save(qpath, queue); print('compare %s: %d models queued (%d new)' % (tag, len(queue), len(new)))

    add = []
    if opt('--slugs'): add = [s.strip() for s in opt('--slugs').split(',') if s.strip()]
    if opt('--batch'): add += [it['slug'] for it in chosen if str(it.get('batch')) == opt('--batch')]
    if opt('--mode'):
        for it in chosen:
            r = load(os.path.join(work, reports, it['slug'] + '.json'), {})
            if r.get('mode') == opt('--mode'): add.append(it['slug'])
    if add:
        known = {it['slug'] for it in chosen}
        bad = [s for s in add if s not in known]
        if bad: print('not chosen in the catalog, skipped:', ', '.join(bad))
        queue += [s for s in add if s in known and s not in queue]
        save(qpath, queue)
        print('queued %d, %d in the queue' % (len([s for s in add if s in known]), len(queue)))

    if opt('--import'):          # another reviewer's export (compare_kit.py): theirs fill gaps; with --force they replace ours
        d = load(opt('--import'), {})
        if d.get('tag') != tag: sys.exit('that file is for --compare %s' % d.get('tag'))
        by_whom, n, kept = d.get('reviewer') or 'reviewer', 0, 0
        for s, v in d.get('verdicts', {}).items():
            if v.get('verdict') not in VERDICTS or s not in {it['slug'] for it in chosen}: continue
            old = verdicts.get(s)
            if old and '--force' not in a and old.get('by', 'skink52') != by_whom:
                if old.get('verdict') != v['verdict']: old.setdefault('others', {})[by_whom] = v
                kept += 1; continue
            verdicts[s] = dict(v, by=by_whom, epoch=time.time()); n += 1
            if s not in queue: queue.append(s)
        save(vpath, verdicts); save(qpath, queue)
        print('imported %d verdicts from %s; %d already had one (theirs kept under "others" where different)' % (n, by_whom, kept))

    if opt('--import-github'):   # the published page's shared log: one comment per save, ```json {"tag","v":{slug:[verdict,note,time]}}```
        import re, subprocess
        repo = opt('--repo') or 'skink52/cs2mapping'
        r = subprocess.run(['gh', 'api', '--paginate', 'repos/%s/issues/%s/comments?per_page=100' % (repo, opt('--import-github'))],
                           capture_output=True, text=True, encoding='utf-8')
        if r.returncode: sys.exit('gh api failed: ' + r.stderr.strip())
        comments = json.loads(r.stdout.replace('][', ','))  # --paginate joins pages
        known, n, who = {it['slug'] for it in chosen}, 0, {}
        for c in comments:                                   # oldest first: a later verdict for a model replaces an earlier one
            m = re.search(r'```json\n(.*?)\n```', c.get('body') or '', re.S)
            try: d = json.loads(m.group(1)) if m else None
            except ValueError: d = None
            if not d or d.get('tag') != tag: continue
            for sl, v in d.get('v', {}).items():
                if sl not in known or not v or v[0] not in VERDICTS: continue
                verdicts[sl] = dict(verdict=v[0], note=(v[1] if len(v) > 1 else '') or '', time=v[2] if len(v) > 2 else c['created_at'][:16],
                                    tags=[t for t in (v[3] if len(v) > 3 else []) if t in TAGS], by=c['user']['login'], epoch=time.time())
                if sl not in queue: queue.append(sl)
                n += 1; who[c['user']['login']] = who.get(c['user']['login'], 0) + 1
        save(vpath, verdicts); save(qpath, queue)
        print('read %d verdicts from %s#%s (%s)' % (n, repo, opt('--import-github'), ', '.join('%s %d' % kv for kv in who.items()) or 'none yet'))

    def stale(s):
        v = verdicts.get(s)
        rp = os.path.join(work, reports, s + '.json')
        return bool(v) and os.path.exists(rp) and os.path.getmtime(rp) > v.get('epoch', 0)

    if '--summary' in a or '--check' in a:
        counts = {k: [s for s in queue if verdicts.get(s, {}).get('verdict') == k and not stale(s)] for k in VERDICTS}
        todo = [s for s in queue if s not in verdicts or stale(s)]
        for k, ss in counts.items(): print('%-9s %4d  %s' % (k, len(ss), ', '.join(ss[:20]) + (' ...' if len(ss) > 20 else '')))
        for t, label in TAGS.items():
            ss = [s for s in queue if t in verdicts.get(s, {}).get('tags', [])]
            if ss: print('  ticked %-30s %4d  %s' % (label, len(ss), ', '.join(ss[:15]) + (' ...' if len(ss) > 15 else '')))
        print('%-9s %4d  %s' % ('to do', len(todo), ', '.join(todo[:20]) + (' ...' if len(todo) > 20 else '')))
        if '--check' in a and (todo or counts['redo']):
            print('NOT READY: %d to review, %d to redo' % (len(todo), len(counts['redo']))); sys.exit(1)
        if '--check' in a: print('READY: every queued model has a verdict, none to redo')

    if '--apply' in a:
        n = 0
        for it in items_of(cat):
            v = verdicts.get(it.get('slug'))
            if not v or it['slug'] not in queue: continue
            rv = {k: v[k] for k in ('verdict', 'note', 'time') if k in v}
            if tag:
                it.setdefault('review_compare', {})[tag] = rv
                it['rebuild'] = 'keep' if v['verdict'] in ('keepold', 'redo') else 'shadow' if v['verdict'] == 'shadow' else tag
            else: it['review'] = rv
            if v['verdict'] == 'unusable':
                it['chosen'] = False; it['skip_reason'] = 'review: unusable fit' + (' (%s)' % v['note'] if v.get('note') else '')
            elif v['verdict'] == 'usable':
                it['fit_note'] = 'usable despite the fit (model type)' + (': ' + v['note'] if v.get('note') else '')
            n += 1
        with open(cat_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(cat, indent=1, ensure_ascii=False) + '\n')
        print('applied %d verdicts to %s' % (n, cat_path))

    if '--serve' in a:
        serve(int(opt('--port') or 8765), work, chosen, qpath, vpath, stale, tag, reports)


PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Model fit review</title><style>
body{margin:0;font:14px system-ui,sans-serif;background:#1d2128;color:#dde}
header{position:sticky;top:0;background:#262b34;padding:8px 14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap;z-index:2;border-bottom:1px solid #3a404c}
h1{font-size:16px;margin:0 8px 0 0} .meta{color:#9aa} button{font:inherit;padding:7px 12px;border-radius:6px;border:1px solid #4a5160;background:#323845;color:#eef;cursor:pointer}
button.v{min-width:180px} button.on{outline:3px solid #fff} .good{background:#2e6b3a}.redo{background:#7a5a1e}.usable{background:#2c5577}.unusable{background:#7a2e2e}.keepold{background:#5a3a6e}
.stale{color:#f8b} input[type=text]{flex:1;min-width:240px;padding:7px;border-radius:6px;border:1px solid #4a5160;background:#14171c;color:#eef}
main{padding:10px 14px} figure{margin:0 0 14px} figcaption{color:#9aa;margin:4px 0} img{max-width:100%;background:#2c313a;border-radius:4px}
.row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:14px} #list{font-size:12px;color:#9aa;max-width:100%}
#list span{display:inline-block;margin:2px 4px;padding:1px 5px;border-radius:4px;cursor:pointer;background:#2a2f38}
#list span.cur{outline:1px solid #fff}
</style></head><body>
<header><h1 id="t"></h1><span class="meta" id="m"></span>
<button onclick="go(-1)">&larr; Prev</button><button onclick="go(1)">Next &rarr;</button><button onclick="nextTodo()">Next to do</button>
<span class="meta" id="c"></span></header>
<header><button class="v good" onclick="vote('good')">1 &nbsp;Good fit</button><button class="v redo" onclick="vote('redo')">2 &nbsp;Bad fit - redo</button>
<button class="v usable" onclick="vote('usable')">3 &nbsp;Bad fit, model type - usable</button><button class="v unusable" onclick="vote('unusable')">4 &nbsp;Bad fit, model type - unusable</button><button class="v keepold" id="ko" onclick="vote('keepold')" style="display:none">5 &nbsp;Old build better - keep old</button>
<input type="text" id="note" placeholder="note (what is wrong, where) - saved with the verdict"><span id="s" class="meta"></span></header>
<main><div id="pics"></div><div id="list"></div></main>
<script>
let Q=[],i=0;const CMP=__COMPARE__;if(CMP){document.getElementById('ko').style.display='';document.title='Compare: old vs '+CMP}
async function load(){Q=await (await fetch('/api/queue')).json();const h=decodeURIComponent(location.hash.slice(1));const k=Q.findIndex(x=>x.slug==h);i=k>=0?k:Math.max(0,Q.findIndex(x=>!x.verdict||x.stale));show()}
function show(){if(!Q.length){document.getElementById('t').textContent='Nothing queued';return}
 const q=Q[i];location.hash=encodeURIComponent(q.slug);
 document.getElementById('t').textContent=q.slug;document.getElementById('m').textContent=q.title+' - mode '+q.mode+' - batch '+q.batch;
 const done=Q.filter(x=>x.verdict&&!x.stale).length;document.getElementById('c').textContent=(i+1)+' / '+Q.length+'  ('+done+' reviewed)';
 document.getElementById('note').value=q.note||'';
 document.querySelectorAll('button.v').forEach(b=>b.classList.toggle('on',!!q.verdict&&b.classList.contains(q.verdict)));
 document.getElementById('s').innerHTML=q.verdict?(q.stale?'<span class="stale">verdict older than the last conversion: review again</span>':'saved '+q.time):'';
 const P=q.pics,f=(k,l)=>P[k]?'<figure><figcaption>'+l+'</figcaption><img src="/img/'+P[k]+'?'+q.mtime+'"></figure>':'';
 if(CMP){document.getElementById('pics').innerHTML=f('old','OLD build (current library), posed by CS2\'s own animations')+f('new','NEW build ('+CMP+' trial), posed by CS2\'s own animations')+'<div style="max-width:560px">'+f('source','GMod reference (the target)')+'</div>'}else
 document.getElementById('pics').innerHTML='<div class="row"><div>'+f('source','GMod reference (the target)')+'</div><div>'+f('bind','New: bind pose on the CS2 skeleton')+'</div></div>'+f('cs2','New: posed by CS2\'s own animations, as in game (skin check)')+f('poses','New: still poses')+'<div class="row"><div>'+f('hands','New: hands')+'</div><div>'+f('fp','New: first person')+'</div></div>';
 document.getElementById('list').innerHTML=Q.map((x,k)=>'<span class="'+(k==i?'cur ':'')+'" onclick="i='+k+';show()">'+(x.verdict&&!x.stale?({good:'&#10003;',redo:'&#8635;',usable:'~',unusable:'&#10007;',keepold:'&#8617;'})[x.verdict]+' ':'')+x.slug+'</span>').join('');
 window.scrollTo(0,0)}
function go(d){i=(i+d+Q.length)%Q.length;show()}
function nextTodo(){for(let k=1;k<=Q.length;k++){const j=(i+k)%Q.length;if(!Q[j].verdict||Q[j].stale){i=j;show();return}}alert('Every model has a verdict.')}
async function vote(v){const q=Q[i];const note=document.getElementById('note').value;
 const r=await fetch('/api/verdict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({slug:q.slug,verdict:v,note})});
 if(!r.ok){alert('not saved: '+await r.text());return}Object.assign(q,await r.json());nextTodo();if(Q.every(x=>x.verdict&&!x.stale))show()}
document.addEventListener('keydown',e=>{if(e.target.id=='note'){if(e.key=='Escape')e.target.blur();return}
 const m={'1':'good','2':'redo','3':'usable','4':'unusable'};if(CMP)m['5']='keepold';if(m[e.key])vote(m[e.key]);else if(e.key=='ArrowRight')go(1);else if(e.key=='ArrowLeft')go(-1)});
load();
</script></body></html>"""


def serve(port, work, chosen, qpath, vpath, stale, tag=None, reports='reports'):
    by = {it['slug']: it for it in chosen}
    prev = os.path.join(work, 'preview')
    dirs = {'p': prev, 'o': os.path.join(work, 'compare', 'old'), 'n': os.path.join(work, 'compare', 'new')}

    def entry(s, verdicts):
        it = by.get(s, {}); r = load(os.path.join(work, reports, s + '.json'), {})
        pics = {k: 'p/%s_%s.png' % (s, k) for k, _ in PICS if os.path.exists(os.path.join(prev, '%s_%s.png' % (s, k)))}
        if tag:
            pics = {k: v for k, v in pics.items() if k == 'source'}
            for k, d in (('old', 'o'), ('new', 'n')):
                if os.path.exists(os.path.join(dirs[d], s + '_cs2.png')): pics[k] = '%s/%s_cs2.png' % (d, s)
        v = verdicts.get(s, {})
        rp = os.path.join(work, reports, s + '.json')
        return dict(slug=s, title=it.get('name') or it.get('title', ''), batch=it.get('batch'), mode=r.get('mode', '?'), pics=pics,
                    mtime=int(os.path.getmtime(rp)) if os.path.exists(rp) else 0,
                    verdict=v.get('verdict'), note=v.get('note', ''), time=v.get('time', ''), stale=stale(s))

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x): pass

        def send(self, code, body, ctype):
            self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Cache-Control', 'no-store')
            self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            p = urllib.parse.urlparse(self.path).path
            if p == '/':
                return self.send(200, PAGE.replace('__COMPARE__', json.dumps(tag or '')).encode(), 'text/html; charset=utf-8')
            if p == '/api/queue':
                verdicts = load(vpath, {})
                return self.send(200, json.dumps([entry(s, verdicts) for s in load(qpath, []) if s in by]).encode(), 'application/json')
            if p.startswith('/img/'):
                d, _, name = urllib.parse.unquote(p[5:]).partition('/')      # the three picture folders only
                name = os.path.basename(name)
                if d not in dirs: return self.send(404, b'not found', 'text/plain')
                f = os.path.join(dirs[d], name)
                if name.endswith('.png') and os.path.isfile(f):
                    return self.send(200, open(f, 'rb').read(), 'image/png')
            self.send(404, b'not found', 'text/plain')

        def do_POST(self):
            if self.path != '/api/verdict': return self.send(404, b'not found', 'text/plain')
            try:
                d = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
                s, v = d['slug'], d['verdict']
                assert s in by and v in VERDICTS
            except Exception as e:  # noqa: BLE001
                return self.send(400, str(e).encode(), 'text/plain')
            verdicts = load(vpath, {})
            verdicts[s] = dict(verdict=v, note=str(d.get('note', ''))[:500], time=time.strftime('%Y-%m-%d %H:%M'), epoch=time.time())
            save(vpath, verdicts)
            self.send(200, json.dumps(entry(s, verdicts)).encode(), 'application/json')

    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), H)
    print('review page: http://127.0.0.1:%d  (Ctrl+C to stop; verdicts in %s)' % (port, vpath), flush=True)
    srv.serve_forever()


if __name__ == '__main__':
    main()
