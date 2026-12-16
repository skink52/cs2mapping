"""A review kit to hand to another reviewer (the server manager): old build against a trial rebuild, both posed by CS2, as one folder
that opens in any browser with no server (index.html + JPEGs), zipped for a private release.

usage: python compare_kit.py catalog.json <tag> <out dir> [--zip] [--slugs a,b] [--repo skink52/cs2mapping --issue 1]
    reads, per build (new = the <tag> trial, shadow = the GMod-proportions build, old = the library), <work>/compare/site/<build>/:
      <slug>_anim.jpg, <slug>_strip.jpg, <slug>_info.json (CS2VIEW_SITE=1 cs2view.py) and <slug>_fp.png (fpview.py);
    and <work>/preview/<slug>_source.png, <work>/reports_<tag>/<slug>.json
    writes <out dir>/index.html, models.js, pics/  (+ <out dir>.zip with --zip)

Models are ordered by how much the picture changed between the builds (most first), so the likely problems come first.
Shared progress without a server: verdicts are posted as comments on one GitHub issue (--repo/--issue) and read back from it, so every
reviewer sees the same list (latest verdict per model wins). Saving needs the reviewer's own GitHub token (classic, public_repo scope),
pasted into the page and kept in that browser; reading needs none. `review.py catalog.json --compare <tag> --import-github <issue>`
pulls the results; "Export" still saves a JSON file for --import. The kit holds pictures only (published by the review-pages workflow).
"""
import json, os, re, shutil, sys, zipfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch  # noqa: E402
from review import VERDICTS, TAGS  # noqa: E402


# the builds side by side on the page, per kit tag. "fix1": re-review of the shipped shadow build's fixes (skink52 16 Dec 2026: "update page to
# review new fixed versions"): new = fixed, old = the build reviewed (its site/shadow pictures)
BUILD_LABELS = {None: [['new', 'NEW (trial)'], ['shadow', 'SHADOW (GMod proportions)'], ['old', 'OLD (library)']],
                'fix1': [['new', 'FIXED (16 Dec: jiggle hair/capes/tails, arm fixes)'], ['old', 'AS REVIEWED (shadow)']],
                'fix2': [['new', 'JIGGLE (GMod settings, physics simulated: stand, run, stop, turn)'], ['old', 'FIRST REVIEW (shadow)']],
                'fix3': [['new', 'JIGGLE FIXED (hair that hung from the hips now on the head; per-model tuning)'], ['old', 'AS REVIEWED (jiggle)']]}


# per kit tag: the verdict buttons (keys from review.VERDICTS, so --import-github still reads them), the problem boxes and the page's intro.
# "fix1" (skink52 16 Dec 2026: "update the buttons to better reflect the new options")
KIT_VERDICTS = {'fix3': {'good': 'Jiggle looks right', 'redo': 'Jiggle wrong - redo (note what)', 'keepold': 'Better without jiggle',
                         'unusable': 'Unusable - remove it'}, 'fix2': {'good': 'Jiggle looks right', 'redo': 'Jiggle wrong - redo (note what)', 'keepold': 'Better without jiggle',
                         'unusable': 'Unusable - remove it'}, 'fix1': {'good': 'Fixed - looks good', 'redo': 'Still wrong - redo (note what)', 'keepold': 'As reviewed was better',
                         'unusable': 'Unusable - remove it'}}
KIT_TAGS = {'fix3': ['jiggle_rest', 'needs_jiggle', 'clipping', 'see_through', 'arms_wrists', 'hands', 'feet'], 'fix2': ['jiggle_rest', 'needs_jiggle', 'clipping', 'see_through', 'arms_wrists', 'hands', 'feet'], 'fix1': ['arms_wrists', 'hands', 'neck', 'back', 'feet', 'limbs_spiky', 'see_through', 'clipping', 'jiggle_rest', 'needs_jiggle']}
KIT_HELP = {None: '''Each model in three builds, all posed by Counter-Strike 2's own animations: <b>NEW</b> (the __TAG__ rebuild, CS2's
skeleton), <b>SHADOW</b> (keeps the Garry's Mod proportions; the gun rides its visible right hand) and <b>OLD</b> (in the library now). From the top:
the run loop (drag a picture sideways to turn all three), first-person hands, then crouch, look up, look down and the neck from the side and behind
(the orange block is a stand-in rifle; on the shadow build the gun rides the visible right hand and the left hand is pulled onto it), and the Garry's Mod original. Pick a verdict (keys 1-6, arrows to move; 1 = the shadow build is best), tick any problems you see, and
add a note when something is wrong. Models whose pictures changed most come first.
''', 'fix1': """Each model in two builds, both posed by Counter-Strike 2's own animations: <b>FIXED</b> (the shipped shadow build after your
review: jiggle bones on tails, long hair, ponytails, capes and straps; arm, hand and stray-skin fixes) and <b>AS REVIEWED</b> (the shadow
build you judged). From the top: the run loop (drag a picture sideways to turn both), first-person hands, then crouch, look up, look down and
the neck from the side and behind, and the Garry's Mod original. The pictures show swinging parts at rest; how they move is for the in-game
check. Pick a verdict (keys 1-4, arrows to move), tick any problems, and add a note when something is wrong. Models whose pictures changed
most come first.""",
            'fix3': """The jiggle models changed after your jiggle review: hair named "tail" (twin tails: Miku, White Rock Shooter and others)
hung from the hips and now hangs from the head; Jinx (Arcane), Miss Fortune and the xenomorph's tail have their own tuning. <b>JIGGLE FIXED</b> is
the new build, simulated the way the game runs it (stands, runs, stops dead, turns, settles); <b>AS REVIEWED</b> is the jiggle build you judged.
Pick a verdict (keys 1-4, arrows to move), tick any problems, and add a note.""",
            'fix2': """The models with jiggle bones (tails, hair, capes, cloth, and whatever else the GMod author made jiggle), now with
<b>GMod's own jiggle settings</b> copied over where the model had them (517 models), and settings estimated from GMod's typical ones
where it didn't. The <b>JIGGLE</b> picture is a physics simulation of the jiggle the way the game runs it: the moving picture stands,
runs, stops dead, turns sharply and settles, so the swing shows; the still poses show where it hangs at rest. <b>FIRST REVIEW</b> is the
shadow build you judged first. Pick a verdict (keys 1-4, arrows to move), tick any problems, and add a note."""}

for _d in (BUILD_LABELS, KIT_VERDICTS, KIT_TAGS):     # fix4: the fix3 redos again, as a fresh page (fix3 kept the old verdicts on them)
    _d['fix4'] = _d['fix3']
_d = None
for _d in (BUILD_LABELS, KIT_VERDICTS, KIT_TAGS): _d['fix5'] = _d['fix3']
BUILD_LABELS['fix5'] = [['new', 'FIXED AGAIN (braids tipped back 28 deg)'], ['old', 'AS REVIEWED (fix4, 18 deg)']]
for _d in (BUILD_LABELS, KIT_VERDICTS, KIT_TAGS): _d['fix6'] = _d['fix3']
BUILD_LABELS['fix6'] = [['new', 'FIXED AGAIN (braids 5 u further back from the neck down)'], ['old', 'AS REVIEWED (fix5)']]
KIT_HELP['fix6'] = """Jinx again: her braids are moved 5 units further back, from nothing where they leave her head to the full 5 units by the base of
her neck, so they clear her upper back and right shoulder. <b>FIXED AGAIN</b> is the new build; <b>AS REVIEWED</b> is the fix5 build."""
BUILD_LABELS['fix4'] = [['new', 'FIXED AGAIN (Jinx braids tipped back; tails and scrolls kept)'], ['old', 'AS REVIEWED (fix3)']]
for _d in (BUILD_LABELS, KIT_VERDICTS, KIT_TAGS): _d['fix7'] = _d['fix3']      # 17 Dec 2026: long jiggle chains held in (gmod2cs2 LONG_JIG_*)
BUILD_LABELS['fix7'] = [['new', 'HELD IN (long chains swing far less)'], ['old', 'AS SHIPPED']]
KIT_HELP['fix7'] = """Models with a long jiggle chain (four or more swinging joints: long hair, braids, ponytails, tails, skirts) went wild in the
gallery's run-and-stop picture (Jinx's braids flew out flat). Each joint of such a chain now swings far less: the whole chain about 30 degrees, or
at most 40% of what the joint had (never more than it had). <b>HELD IN</b> is the new build; <b>AS SHIPPED</b> is the one in the release now. Both
are simulated the way the game runs it (stands, runs, stops dead, turns, settles). Pick a verdict (keys 1-4, arrows to move), tick any problems,
and add a note: too stiff now, still too loose, or hangs wrong at rest."""
for _d in (BUILD_LABELS, KIT_VERDICTS, KIT_TAGS): _d['fix8'] = _d['fix3']      # 17 Dec 2026: fix7 again, long chains first posed hanging (bake_hang)
BUILD_LABELS['fix8'] = [['new', 'HELD IN (long chains swing far less)'], ['old', 'AS SHIPPED']]
KIT_HELP['fix8'] = """Models with a long jiggle chain (four or more swinging joints: long hair, braids, ponytails, tails, skirts, capes) went wild
in the gallery's run-and-stop picture (Jinx's braids flew out flat). Each such chain is now first posed where it hangs under its own weight (stiff
hair that its author made float, like DJ Sona's, stays up), then held to about 30 degrees of swing in all. <b>HELD IN</b> is the new build;
<b>AS SHIPPED</b> is the one in the release now, both simulated the way the game runs them (stands, runs, stops dead, turns, settles). The cost:
when the body leans far (looking down, crouching) the chain keeps more of its shape instead of falling straight down. Pick a verdict (keys 1-4,
arrows to move), tick any problems, and add a note: too stiff now, still too loose, or hangs wrong."""
for _d in (BUILD_LABELS, KIT_VERDICTS, KIT_TAGS): _d['fix9'] = _d['fix3']      # 17 Dec 2026: fix8 again, both builds drawn with the preview's snapping fixed
KIT_VERDICTS['fix9'] = {'good': 'Held in is better', 'keepold': 'As shipped is better', 'usable': 'No jiggle - it looks wrong',   # fix9: 'usable' and
                        'shadow': 'No jiggle - too minor to need it', 'redo': 'Both wrong - redo (note what)'}   # 'shadow' both turn jiggle off ("some ... are so minor its silly")
BUILD_LABELS['fix9'] = [['new', 'HELD IN'], ['old', 'AS SHIPPED']]
KIT_HELP['fix9'] = """The jiggle preview itself snapped: the run pose jumped between 8 samples, standing cut straight to running and back, and the
sharp turn swung the whole model round the spot it started from (about 60 units a frame), which flung every tail and lock of hair. All three
are fixed (the game blends its animations and turns on the spot), and <b>both</b> builds are drawn again with the fixed preview, at 30 frames
a second: <b>HELD IN</b> (long chains posed hanging, about 30 degrees of swing in all) and <b>AS SHIPPED</b> (the release now). What snaps or
flails here is the jiggle itself. Pick a verdict (keys 1-5, arrows to move): held in better, as shipped better, no jiggle because it looks wrong,
no jiggle because it is too minor to need it, or both wrong (add a note), and tick any problems."""
KIT_HELP['fix5'] = """Jinx again: her braids now leave the head tipped 28 degrees back (18 before), so the top quarter clears her back from the
base of the neck down. <b>FIXED AGAIN</b> is the new build (simulated: stands, runs, stops, turns, settles); <b>AS REVIEWED</b> is the fix4 build."""
KIT_HELP['fix4'] = """The models you sent back in the last jiggle review, fixed again: Jinx's braids are tipped back so they rest behind her shoulder
blades; Warwick's tail, Gnar's tail and Ryze's backpack scrolls were being left out as loose props and are back. <b>FIXED AGAIN</b> is the new
build (simulated: stands, runs, stops, turns, settles); <b>AS REVIEWED</b> is what you judged. Pick a verdict (keys 1-4), tick any problems, add a note."""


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
header+header{top:auto;position:static}
h1{font-size:16px;margin:0 6px 0 0} .meta{color:#9aa} button{font:inherit;padding:7px 10px;border-radius:6px;border:1px solid #4a5160;background:#323845;color:#eef;cursor:pointer}
button.on{outline:3px solid #fff} .good{background:#2e6b3a}.redo{background:#7a5a1e}.usable{background:#2c5577}.unusable{background:#7a2e2e}.keepold{background:#5a3a6e}.shadow{background:#2e6b6b} h3{font-size:14px;margin:14px 0 6px}
input,select{font:inherit;padding:7px;border-radius:6px;border:1px solid #4a5160;background:#14171c;color:#eef} #note{width:100%;box-sizing:border-box;margin-bottom:8px}
main{padding:10px 12px} figure{margin:0 0 12px} figcaption{color:#9aa;margin:4px 0} img{max-width:100%;border-radius:4px;background:#2c313a}
#help{color:#9aa;max-width:900px;line-height:1.45} #sync{font-size:12px} .warn{color:#fb8} #by{color:#bdf} #anim{display:flex;gap:16px;flex-wrap:wrap;align-items:flex-end;margin:0 0 12px} .sp{width:280px;height:400px;border-radius:4px;background-color:#2c313a;background-repeat:no-repeat;cursor:grab;touch-action:none}
#tags{display:flex;flex-wrap:wrap;gap:6px 14px;margin:0 0 8px} #tags label{cursor:pointer;color:#cdd}
</style></head><body>
<header><h1 id="t">Player model review</h1><span class="meta" id="m"></span>
<button onclick="go(-1)">&larr;</button><button onclick="go(1)">&rarr;</button><button onclick="nextTodo()">Next to do</button>
<select id="jump" onchange="i=+this.value;show()"></select><span class="meta" id="c"></span>
<span style="flex:1"></span><span id="sync" class="meta"></span><button onclick="connect()" id="cb">Sign in to save</button><button onclick="exportV()">Export</button></header>
<header id="vb"></header>
<main><p id="help">__HELP__<b>Shared progress:</b> verdicts are saved as comments on <a style="color:#9cf" href="https://github.com/__REPO__/issues/__ISSUE__" target="_blank">issue #__ISSUE__</a>,
so every reviewer sees the same list. To save, press <i>Sign in to save</i> and paste a GitHub token (github.com &rarr; Settings &rarr; Developer settings &rarr;
Personal access tokens &rarr; Tokens (classic), scope <code>public_repo</code>); it stays in this browser only. Without one you can still look, and
your verdicts wait in this browser until you sign in. The models belong to their workshop authors; these are pictures of a private test conversion, for review only.</p>
<div id="tags"></div><input id="note" placeholder="note (what is wrong, where)"><div id="by"></div><div id="pics"></div></main>
<script src="models.js?v=__TAG__"></script><script>
const TAGS=__TAGS__;const V=__VERDICTS__,TAG='__TAG__',REPO='__REPO__',ISSUE=__ISSUE__,K='review_'+TAG;
let R={},P=JSON.parse(localStorage.getItem(K+'_pending')||'{}'),TOK=localStorage.getItem(K+'_token')||'',ME=localStorage.getItem(K+'_me')||'',i=0,timer=null,busy=false;
document.getElementById('vb').innerHTML=Object.keys(V).map((k,n)=>'<button class="v '+k+'" onclick="vote(\''+k+'\')">'+(n+1)+' '+V[k]+'</button>').join('');
document.getElementById('tags').innerHTML=Object.entries(TAGS).map(([k,l])=>'<label><input type="checkbox" data-t="'+k+'" onchange="tag(this)"> '+l+'</label>').join('');
function tag(cb){const s=M[i].slug,c=cur(s);const t=new Set((c&&c.tags)||(P[s]&&P[s].tags)||[]);cb.checked?t.add(cb.dataset.t):t.delete(cb.dataset.t);
 if(c){P[s]=Object.assign({},c,{tags:[...t]});delete P[s].by;savePending();if(TOK)later();show(true)}else{window._tags=[...t]}}
const api=(u,o={})=>fetch('https://api.github.com/repos/'+REPO+u,Object.assign({},o,{headers:Object.assign({'Accept':'application/vnd.github+json'},TOK?{'Authorization':'Bearer '+TOK}:{},o.headers||{})}));
const cur=s=>P[s]||R[s];
function status(t){document.getElementById('sync').innerHTML=t}
function savePending(){localStorage.setItem(K+'_pending',JSON.stringify(P))}
async function pull(){try{let page=1,all={};for(;;){const r=await api('/issues/'+ISSUE+'/comments?per_page=100&page='+page);if(!r.ok)throw new Error(r.status==403?'GitHub rate limit (sign in for more)':'HTTP '+r.status);
  const js=await r.json();for(const c of js){const m=/```json\n([\s\S]*?)\n```/.exec(c.body||'');if(!m)continue;try{const d=JSON.parse(m[1]);if(d.tag!=TAG)continue;
   for(const [s,v] of Object.entries(d.v||{}))all[s]={verdict:v[0],note:v[1]||'',time:v[2]||c.created_at.slice(0,16).replace('T',' '),tags:v[3]||[],by:c.user.login}}catch(e){}}
  if(js.length<100)break;page++}R=all;status('shared: '+Object.keys(R).length+' done'+(Object.keys(P).length?', <span class="warn">'+Object.keys(P).length+' not saved yet</span>':''));show(true)}
 catch(e){status('<span class="warn">could not read progress: '+e.message+'</span>')}}
async function push(){if(busy||!TOK||!Object.keys(P).length)return;busy=true;const send=P;P={};savePending();
 const v={};for(const [s,x] of Object.entries(send))v[s]=[x.verdict,x.note,x.time,x.tags||[]];
 const body=Object.keys(v).length+' verdict(s) from '+ME+'\n```json\n'+JSON.stringify({tag:TAG,v})+'\n```';
 try{const r=await api('/issues/'+ISSUE+'/comments',{method:'POST',body:JSON.stringify({body})});if(!r.ok)throw new Error('HTTP '+r.status);
  for(const [s,x] of Object.entries(send))R[s]=Object.assign({},x,{by:ME});status('saved; shared: '+Object.keys(R).length+' done')}
 catch(e){P=Object.assign(send,P);savePending();status('<span class="warn">not saved ('+e.message+'), will retry</span>')}busy=false;show(true)}
function later(){clearTimeout(timer);timer=setTimeout(push,15000);status('<span class="warn">'+Object.keys(P).length+' to save</span> (in a few seconds)')}
async function connect(){const t=prompt('Paste your GitHub token (classic, public_repo scope). Stored in this browser only; empty to sign out.',TOK);if(t===null)return;
 TOK=t.trim();localStorage.setItem(K+'_token',TOK);if(!TOK){ME='';localStorage.removeItem(K+'_me');document.getElementById('cb').textContent='Sign in to save';return}
 const r=await fetch('https://api.github.com/user',{headers:{'Authorization':'Bearer '+TOK}});if(!r.ok){alert('That token did not work (HTTP '+r.status+').');TOK='';localStorage.removeItem(K+'_token');return}
 ME=(await r.json()).login;localStorage.setItem(K+'_me',ME);document.getElementById('cb').textContent='Signed in: '+ME;push()}
function fillJump(){const done=Object.keys(R).length+Object.keys(P).filter(s=>!R[s]).length;document.getElementById('c').textContent=(i+1)+' / '+M.length+' ('+done+' done)';
 document.getElementById('jump').innerHTML=M.map((m,k)=>'<option value="'+k+'"'+(k==i?' selected':'')+'>'+(cur(m.slug)?'✓ ':'')+m.slug+'</option>').join('')}
function show(keep){const m=M[i],s=cur(m.slug)||{};if(!keep){location.hash=encodeURIComponent(m.slug);document.getElementById('note').value=s.note||''}
 document.getElementById('t').textContent=m.slug;document.getElementById('m').textContent=m.title;
 document.querySelectorAll('button.v').forEach(b=>b.classList.toggle('on',b.classList.contains(s.verdict)));
 if(!keep)window._tags=null;const tg=s.tags||window._tags||[];document.querySelectorAll('#tags input').forEach(x=>x.checked=tg.includes(x.dataset.t));
 document.getElementById('by').textContent=s.verdict?(V[s.verdict]+' - '+(P[m.slug]?'you, not saved yet':(s.by||''))+(s.time?', '+s.time:'')+(s.tags&&s.tags.length?' ['+s.tags.map(t=>TAGS[t]||t).join(', ')+']':'')+(s.note?': '+s.note:'')):'';
 fillJump();if(keep){const n=document.getElementById('note');if(!n.value&&document.activeElement!==n)n.value=s.note||'';return}
 const f=(p,l)=>p?'<figure><figcaption>'+l+'</figcaption><img loading="lazy" src="pics/'+p+'?v=__TAG__"></figure>':'';
 const sp=(p,l)=>p?'<figure><figcaption>'+l+'</figcaption><div class="sp" style="background-image:url(pics/'+p+'?v=__TAG__);background-size:'+(SPN*280)+'px 400px"></div></figure>':'';
 const B=m.b||{},gap=m.gap==null?'':' - left arm stretched '+m.gap+' u to reach the gun'+(m.gap>4?' <span class="warn">(check the arm)</span>':'');
 document.getElementById('pics').innerHTML=(BUILDS.some(([k])=>(B[k]||{}).run)?'<h3 class="meta">Physics: stands, runs, stops dead, turns sharply, settles (as in the gallery; skink52 17 Dec 2026: "so i can see if the bones go crazy when velocity changes suddenly")</h3><div id="runs" style="display:flex;gap:16px;flex-wrap:wrap;align-items:flex-end;margin:0 0 12px">'+BUILDS.map(([k,l])=>(B[k]||{}).run?'<figure><figcaption>'+l+'</figcaption><img src="pics/'+B[k].run+'?v=__TAG__" style="height:340px"></figure>':'').join('')+'</div>':'')+'<div id="anim">'+BUILDS.map(([k,l])=>sp((B[k]||{}).anim,l+(k=='shadow'?gap:''))).join('')+'<div class="meta" style="max-width:200px">CS2 run loop. <button onclick="play(!PL)" id="pb">'+(PL?'Pause':'Play')+'</button><br>Drag a picture sideways to turn all three round (the paused run pose).</div></div>'
 +'<h3 class="meta">First-person hands (rifle, pistol, knife idle)</h3>'+BUILDS.map(([k,l])=>f((B[k]||{}).fp,l)).join('')
 +'<h3 class="meta">Crouch, look up, look down, neck from the side and behind</h3>'+BUILDS.map(([k,l])=>f((B[k]||{}).strip,l)).join('')
 +'<div style="max-width:560px">'+f(m.src,'Garry\'s Mod original (the target)')+'</div>'+(m.warn?'<p class="meta">converter notes: '+m.warn+'</p>':'');
 window.scrollTo(0,0);hook();frame()}
const BUILDS=__BUILDS__;const RUNF=__RUNF__,TURN=__TURN__,SPN=RUNF+TURN;let PL=true,RF=0,ANG=0,TM=null;
function frame(){const k=PL?RF:RUNF+ANG;document.querySelectorAll('.sp').forEach(e=>e.style.backgroundPosition=(-k*280)+'px 0')}
function play(on){PL=on;clearInterval(TM);if(on)TM=setInterval(()=>{RF=(RF+1)%RUNF;frame()},110);const b=document.getElementById('pb');if(b)b.textContent=on?'Pause':'Play';frame()}
function hook(){document.querySelectorAll('.sp').forEach(e=>{let x0=null,a0=0;e.onpointerdown=v=>{x0=v.clientX;a0=ANG;play(false);e.setPointerCapture(v.pointerId)};
 e.onpointermove=v=>{if(x0===null)return;ANG=((a0+Math.round((v.clientX-x0)/20))%TURN+TURN)%TURN;frame()};e.onpointerup=e.onpointercancel=()=>{x0=null}})}
play(true);
function go(d){i=(i+d+M.length)%M.length;show()}
function nextTodo(){for(let k=1;k<=M.length;k++){const j=(i+k)%M.length;if(!cur(M[j].slug)){i=j;show();return}}alert('Every model has a verdict.')}
function vote(v){const n=new Date(),t=n.getFullYear()+'-'+String(n.getMonth()+1).padStart(2,'0')+'-'+String(n.getDate()).padStart(2,'0')+' '+n.toTimeString().slice(0,5);
 const s0=M[i].slug,c0=cur(s0);P[s0]={verdict:v,note:document.getElementById('note').value,time:t,tags:(c0&&c0.tags)||window._tags||[]};window._tags=null;savePending();if(TOK)later();else status('<span class="warn">'+Object.keys(P).length+' kept in this browser: sign in to save</span>');show(true);nextTodo()}
document.getElementById('note').oninput=e=>{const s=M[i].slug,c=cur(s);if(c){P[s]=Object.assign({},c,{note:e.target.value});delete P[s].by;savePending();if(TOK)later()}};
function exportV(){const b=new Blob([JSON.stringify({tag:TAG,reviewer:ME||'reviewer',verdicts:Object.assign({},R,P)},null,1)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='review_'+TAG+'_'+(ME||'reviewer')+'.json';a.click()}
document.addEventListener('keydown',e=>{if(e.target.tagName=='INPUT'){if(e.key=='Escape')e.target.blur();return}
 const ks=Object.keys(V);if(ks[+e.key-1])vote(ks[+e.key-1]);else if(e.key=='ArrowRight')go(1);else if(e.key=='ArrowLeft')go(-1)});
window.addEventListener('pagehide',()=>{if(TOK&&Object.keys(P).length)push()});
if(ME)document.getElementById('cb').textContent='Signed in: '+ME;
const h=decodeURIComponent(location.hash.slice(1)),k=M.findIndex(m=>m.slug==h);i=k>=0?k:0;show();
pull().then(()=>{if(k<0&&cur(M[i].slug))nextTodo();push()});setInterval(pull,180000);
</script></body></html>"""


MULTI_JIG = 3      # joints in one chain


def multi_jiggle(slug):
    """the model has a jiggle chain of MULTI_JIG or more joints (from its conversion log)"""
    p = os.path.join(r'C:\source1\playermodels\logs\models', slug + '.log')
    if not os.path.exists(p): return True
    return any(int(n) >= MULTI_JIG for n in re.findall(r'kept as (\d+) jiggle joints', open(p, encoding='utf-8', errors='replace').read()))


def main():
    a = sys.argv[1:]
    if len(a) < 3: print(__doc__); sys.exit(2)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    cat = json.load(open(a[0], encoding='utf-8')); tag, out = a[1], a[2]
    work = fetch.paths(cat)['work']
    only = set(opt('--slugs').split(',')) if opt('--slugs') else None
    if only and tag in ('fix2', 'fix3', 'fix4', 'fix5', 'fix6', 'fix7', 'fix8', 'fix9'):          # only models with a multi-joint jiggle chain need a look (skink52 16 Dec 2026: "doesnt need the simple
        only = {s for s in only if multi_jiggle(s)} | set((opt('--also') or '').split(',')) - {''}   # --also: on the page whatever their jiggle (non-jiggle redos)       # only 1 or a few jiggle bones manually reviewed, just multi bones")
    site, prev = opt('--site') or os.path.join(work, 'compare', 'site'), os.path.join(work, 'preview')   # --site: another <build> root (a re-review)
    pics = os.path.join(out, 'pics'); os.makedirs(pics, exist_ok=True)
    models = []
    items = [it for it in cat['items'] if it.get('chosen') and it.get('slug') and (not only or it['slug'] in only)]
    for n, it in enumerate(items, 1):
        s = it['slug']
        b, gap = {}, None
        for d in ('new', 'shadow', 'old'):
            x = {}
            for kind, ext in (('anim', 'jpg'), ('strip', 'jpg'), ('fp', 'png'), ('run', 'gif')):    # run: the physics demo GIF (stand, run, stop dead, turn, settle), as in the gallery
                p_ = os.path.join(site, d, '%s_%s.%s' % (s, kind, ext))
                if not os.path.exists(p_): continue
                n_ = '%s_%s_%s.%s' % (s, d, kind, 'gif' if ext == 'gif' else 'jpg')
                if ext == 'png': jpg(p_, os.path.join(pics, n_), 1268)
                else: shutil.copyfile(p_, os.path.join(pics, n_))
                x[kind] = n_
            inf = os.path.join(site, d, s + '_info.json')
            if d == 'shadow' and os.path.exists(inf): gap = json.load(open(inf)).get('left_hand_gap')
            if x: b[d] = x
        if 'new' not in b or 'old' not in b: continue
        src = os.path.join(prev, s + '_source.png')
        has_src = os.path.exists(src)
        if has_src: jpg(src, os.path.join(pics, s + '_src.jpg'), 560)
        r = json.load(open(os.path.join(work, 'reports_' + tag, s + '.json'), encoding='utf-8')) if os.path.exists(os.path.join(work, 'reports_' + tag, s + '.json')) else {}
        ch = change(Image.open(os.path.join(site, 'old', s + '_strip.jpg')), Image.open(os.path.join(site, 'new', s + '_strip.jpg'))) \
            if os.path.exists(os.path.join(site, 'old', s + '_strip.jpg')) and os.path.exists(os.path.join(site, 'new', s + '_strip.jpg')) else 0.0
        models.append(dict(slug=s, title='%s - by %s' % (it.get('title', ''), it.get('author', '')), b=b, gap=gap,
                           src=s + '_src.jpg' if has_src else '', warn='; '.join(r.get('warnings', []))[:600], change=round(ch, 2)))
        if n % 100 == 0: print('%d/%d' % (n, len(items)), flush=True)
    models.sort(key=lambda m: -m['change'])
    open(os.path.join(out, 'models.js'), 'w', encoding='utf-8').write('const M=' + json.dumps(models, ensure_ascii=False) + ';\n')
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(PAGE.replace('__HELP__', KIT_HELP.get(tag, KIT_HELP[None])).replace('__VERDICTS__', json.dumps(KIT_VERDICTS.get(tag, VERDICTS))).replace('__TAGS__', json.dumps({k: TAGS[k] for k in KIT_TAGS.get(tag, TAGS)})).replace('__TAG__', tag).replace('__BUILDS__', json.dumps(BUILD_LABELS.get(tag, BUILD_LABELS[None])))
                                                                     .replace('__RUNF__', str(int(opt('--runf', 6)))).replace('__TURN__', str(int(opt('--turn', 8))))
                                                                     .replace('__REPO__', opt('--repo', 'skink52/cs2mapping')).replace('__ISSUE__', str(int(opt('--issue', 1)))))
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
