"""A review kit to hand to another reviewer (the server manager): old build against a trial rebuild, both posed by CS2, as one folder
that opens in any browser with no server (index.html + JPEGs), zipped for a private release.

usage: python compare_kit.py catalog.json <tag> <out dir> [--zip] [--width 900] [--slugs a,b]
    reads <work>/compare/old|new/<slug>_cs2.png (cs2view.py), <work>/preview/<slug>_source.png, <work>/reports_<tag>/<slug>.json
    writes <out dir>/index.html, models.js, pics/<slug>_{old,new,src}.jpg  (+ <out dir>.zip with --zip)

Models are ordered by how much the picture changed between the builds (most first), so the likely problems come first.
The reviewer types their name, gives each model one of the five verdicts of review.py --compare (keys 1-5) and a note; verdicts stay
in the browser (localStorage) and "Export verdicts" saves review_<tag>_<name>.json, which `review.py catalog.json --compare <tag>
--import <file>` merges in. The kit holds pictures of converted workshop models: share it privately only (the models aren't ours).
"""
import json, os, sys, zipfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch  # noqa: E402
from review import VERDICTS  # noqa: E402


def jpg(src, dst, width):
    im = Image.open(src).convert('RGB')
    if im.width > width: im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dst, 'JPEG', quality=78, optimize=True)
    return im


def change(a, b):
    a, b = np.asarray(a.convert('L').resize((200, 84)), float), np.asarray(b.convert('L').resize((200, 84)), float)
    return float(np.abs(a - b).mean())


PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Player model review: old vs __TAG__</title><style>
body{margin:0;font:14px system-ui,sans-serif;background:#1d2128;color:#dde}
header{position:sticky;top:0;background:#262b34;padding:8px 12px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;z-index:2;border-bottom:1px solid #3a404c}
h1{font-size:16px;margin:0 6px 0 0} .meta{color:#9aa} button{font:inherit;padding:7px 10px;border-radius:6px;border:1px solid #4a5160;background:#323845;color:#eef;cursor:pointer}
button.on{outline:3px solid #fff} .good{background:#2e6b3a}.redo{background:#7a5a1e}.usable{background:#2c5577}.unusable{background:#7a2e2e}.keepold{background:#5a3a6e}
input,select{font:inherit;padding:7px;border-radius:6px;border:1px solid #4a5160;background:#14171c;color:#eef} #note{flex:1;min-width:200px}
main{padding:10px 12px} figure{margin:0 0 12px} figcaption{color:#9aa;margin:4px 0} img{max-width:100%;border-radius:4px;background:#2c313a}
#help{color:#9aa;max-width:900px;line-height:1.45}
</style></head><body>
<header><h1 id="t">Player model review</h1><span class="meta" id="m"></span>
<button onclick="go(-1)">&larr;</button><button onclick="go(1)">&rarr;</button><button onclick="nextTodo()">Next to do</button>
<select id="jump" onchange="i=+this.value;show()"></select><span class="meta" id="c"></span>
<span style="flex:1"></span>name <input id="who" size="10" placeholder="your name"><button onclick="exportV()">Export verdicts</button></header>
<header id="vb"></header>
<main><p id="help">Each model: the <b>old</b> build (in the library now) and the <b>new</b> __TAG__ build, both posed by Counter-Strike 2's own
animations (front and side), and the Garry's Mod original. Pick a verdict (keys 1-5, arrows to move) and add a note if something is
wrong (where: neck, shoulders, back, hands, feet, see-through). Verdicts stay in this browser; when done (or any time), press
<b>Export verdicts</b> and send the file back. Models whose pictures changed most come first. The models belong to their workshop authors; these are pictures of a private test conversion, for review only.</p><input id="note" placeholder="note (what is wrong, where)" style="width:100%;box-sizing:border-box;margin-bottom:10px"><div id="pics"></div></main>
<script src="models.js"></script><script>
const V=__VERDICTS__,KEY='review___TAG__';let S=JSON.parse(localStorage.getItem(KEY)||'{}'),i=0;
const who=document.getElementById('who');who.value=localStorage.getItem(KEY+'_who')||'';who.onchange=()=>localStorage.setItem(KEY+'_who',who.value.trim());
document.getElementById('vb').innerHTML=Object.keys(V).map((k,n)=>'<button class="v '+k+'" onclick="vote(\''+k+'\')">'+(n+1)+' '+V[k]+'</button>').join('');
function save(){localStorage.setItem(KEY,JSON.stringify(S))}
function fillJump(){document.getElementById('jump').innerHTML=M.map((m,k)=>'<option value="'+k+'"'+(k==i?' selected':'')+'>'+(S[m.slug]?'✓ ':'')+m.slug+'</option>').join('')}
function show(){const m=M[i],s=S[m.slug]||{};location.hash=encodeURIComponent(m.slug);
 document.getElementById('t').textContent=m.slug;document.getElementById('m').textContent=m.title;
 document.getElementById('c').textContent=(i+1)+' / '+M.length+' ('+Object.keys(S).length+' done)';
 document.getElementById('note').value=s.note||'';
 document.querySelectorAll('button.v').forEach(b=>b.classList.toggle('on',b.classList.contains(s.verdict)));
 const f=(p,l)=>p?'<figure><figcaption>'+l+'</figcaption><img loading="lazy" src="pics/'+p+'"></figure>':'';
 document.getElementById('pics').innerHTML=f(m.old,'OLD build (now in the library)')+f(m.new,'NEW build (__TAG__)')+'<div style="max-width:560px">'+f(m.src,'Garry\'s Mod original (the target)')+'</div>'+(m.warn?'<p class="meta">converter notes: '+m.warn+'</p>':'');
 fillJump();window.scrollTo(0,0)}
function go(d){i=(i+d+M.length)%M.length;show()}
function nextTodo(){for(let k=1;k<=M.length;k++){const j=(i+k)%M.length;if(!S[M[j].slug]){i=j;show();return}}alert('Every model has a verdict - press Export verdicts.')}
function vote(v){if(!who.value.trim()){alert('Type your name first (top right).');who.focus();return}
 S[M[i].slug]={verdict:v,note:document.getElementById('note').value,time:(d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')+' '+d.toTimeString().slice(0,5))(new Date())};save();nextTodo()}
document.getElementById('note').oninput=e=>{const m=M[i];if(S[m.slug]){S[m.slug].note=e.target.value;save()}};
function exportV(){const n=(who.value.trim()||'reviewer').replace(/[^\w-]/g,'_');const b=new Blob([JSON.stringify({tag:'__TAG__',reviewer:who.value.trim(),verdicts:S},null,1)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='review___TAG___'+n+'.json';a.click()}
document.addEventListener('keydown',e=>{if(e.target.tagName=='INPUT'){if(e.key=='Escape')e.target.blur();return}
 const ks=Object.keys(V);if(ks[+e.key-1])vote(ks[+e.key-1]);else if(e.key=='ArrowRight')go(1);else if(e.key=='ArrowLeft')go(-1)});
const h=decodeURIComponent(location.hash.slice(1)),k=M.findIndex(m=>m.slug==h);i=k>=0?k:Math.max(0,M.findIndex(m=>!S[m.slug]));show();
</script></body></html>"""


def main():
    a = sys.argv[1:]
    if len(a) < 3: print(__doc__); sys.exit(2)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    cat = json.load(open(a[0], encoding='utf-8')); tag, out = a[1], a[2]
    work = fetch.paths(cat)['work']; width = int(opt('--width', 900))
    only = set(opt('--slugs').split(',')) if opt('--slugs') else None
    cdir, prev = os.path.join(work, 'compare'), os.path.join(work, 'preview')
    pics = os.path.join(out, 'pics'); os.makedirs(pics, exist_ok=True)
    models = []
    items = [it for it in cat['items'] if it.get('chosen') and it.get('slug') and (not only or it['slug'] in only)]
    for n, it in enumerate(items, 1):
        s = it['slug']
        o, w = os.path.join(cdir, 'old', s + '_cs2.png'), os.path.join(cdir, 'new', s + '_cs2.png')
        if not (os.path.exists(o) and os.path.exists(w)): continue
        io = jpg(o, os.path.join(pics, s + '_old.jpg'), width); iw = jpg(w, os.path.join(pics, s + '_new.jpg'), width)
        src = os.path.join(prev, s + '_source.png')
        has_src = os.path.exists(src)
        if has_src: jpg(src, os.path.join(pics, s + '_src.jpg'), 560)
        r = json.load(open(os.path.join(work, 'reports_' + tag, s + '.json'), encoding='utf-8')) if os.path.exists(os.path.join(work, 'reports_' + tag, s + '.json')) else {}
        models.append(dict(slug=s, title='%s - by %s' % (it.get('title', ''), it.get('author', '')), old=s + '_old.jpg', new=s + '_new.jpg',
                           src=s + '_src.jpg' if has_src else '', warn='; '.join(r.get('warnings', []))[:600], change=round(change(io, iw), 2)))
        if n % 100 == 0: print('%d/%d' % (n, len(items)), flush=True)
    models.sort(key=lambda m: -m['change'])
    open(os.path.join(out, 'models.js'), 'w', encoding='utf-8').write('const M=' + json.dumps(models, ensure_ascii=False) + ';\n')
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(PAGE.replace('__VERDICTS__', json.dumps(VERDICTS)).replace('__TAG__', tag))
    print('%d models in %s' % (len(models), out))
    if '--zip' in a:
        z = out.rstrip('/\\') + '.zip'
        with zipfile.ZipFile(z + '.tmp', 'w', zipfile.ZIP_STORED) as zf:      # JPEGs don't compress further
            base = os.path.basename(out.rstrip('/\\'))
            for root, _, fs in os.walk(out):
                for f in fs: zf.write(os.path.join(root, f), os.path.join(base, os.path.relpath(os.path.join(root, f), out)))
        os.replace(z + '.tmp', z); print(z, '%.0f MB' % (os.path.getsize(z) / 1e6))


if __name__ == '__main__':
    main()
