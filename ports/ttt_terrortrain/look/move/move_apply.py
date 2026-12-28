"""move_apply.py check | go | back | build : the moving outside (skybox map, materials, one model) into the addon ttt_terrortrain. AI-generated (Claude)
 check  what would happen; changes nothing      go    backs up every file it touches to F:/CS2Offload/terrortrain_20261228/<time>, then copies the staged files
 back   puts everything back as before the last go (files that were new are moved aside, not deleted)      build  the full compile (build_maps.ps1 final) under the watchdog"""
import sys,os,json,hashlib,shutil,time,subprocess,glob
A='C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/%s/csgo_addons/ttt_terrortrain'; C,G=A%'content',A%'game'; S='D:/work/terrortrain/stage_move'; B='F:/CS2Offload/terrortrain_20261228/move'; W='D:/work/terrortrain'
sha=lambda f:hashlib.sha256(open(f,'rb').read()).hexdigest()
def files(): return [f.replace('\\','/')[len(S)+1:] for f in glob.glob(S+'/**/*',recursive=True) if os.path.isfile(f)]
def busy():
    t=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower(); q=[p for p in('cs2.exe','resourcecompiler.exe','vrad3.exe') if p in t]
    if os.path.exists('C:/cs2server/slime_server.lock'): q.append('slime_server.lock')
    if os.path.exists('D:/work/GPU_RESERVED.txt'): q.append('GPU_RESERVED.txt')
    return q
def main(a):
    F=files(); new=[f for f in F if not os.path.exists(C+'/'+f)]; ch=[f for f in F if f not in new and sha(C+'/'+f)!=sha(S+'/'+f)]; src=json.load(open(W+'/move/src.json')) if os.path.exists(W+'/move/src.json') else {}
    m='maps/ttt_terrortrain_3dskybox.vmap'; bad=[]; cur=sha(C+'/'+m)
    if cur not in (src.get('from'),src.get('to')): bad.append('the map in the addon is neither the one the look pass was made from nor its result: run move/sky.py map again on the present one')
    print('%d staged files: %d new, %d changed'%(len(F),len(new),len(ch))); print('in the way:',busy() or 'nothing'); [print('FAULT',b) for b in bad]
    if a=='check': return 1 if bad else 0
    if a=='go':
        if busy() or bad: return 2
        d=B+'/'+time.strftime('%Y%m%d_%H%M%S'); os.makedirs(d); 
        for f in ch: os.makedirs(os.path.dirname(d+'/content/'+f),exist_ok=True); shutil.copy2(C+'/'+f,d+'/content/'+f)
        gm=[f for f in ('maps/ttt_terrortrain_3dskybox.vpk',) if os.path.exists(G+'/'+f)]
        for f in gm: os.makedirs(os.path.dirname(d+'/game/'+f),exist_ok=True); shutil.copy2(G+'/'+f,d+'/game/'+f)
        for f in ch: 
            if sha(C+'/'+f)!=sha(d+'/content/'+f): print('backup differs',f); return 3
        json.dump(dict(new=new,changed=ch,game=gm),open(d+'/list.json','w'))
        for f in new+ch: os.makedirs(os.path.dirname(C+'/'+f),exist_ok=True); shutil.copy2(S+'/'+f,C+'/'+f)
        print('done, backup',d); return 0
    if a=='back':
        if busy(): return 2
        L=sorted(glob.glob(B+'/2*/list.json')); d=os.path.dirname(L[0]).replace('\\','/'); n={}   # the first go of this pass holds the present look
        for l in L[::-1]:
            q=json.load(open(l)); dd=os.path.dirname(l)
            for f in q['new']:
                if os.path.exists(C+'/'+f): os.makedirs(os.path.dirname(B+'/taken_out/'+f),exist_ok=True); shutil.move(C+'/'+f,B+'/taken_out/'+f)
            for f in q['changed']: shutil.copy2(dd+'/content/'+f,C+'/'+f)
            for f in q['game']: shutil.copy2(dd+'/game/'+f,G+'/'+f)
        print('as before',d); return 0
    if a=='build':
        if busy(): return 2
        return subprocess.run([sys.executable,'C:/source1/cs2port/autoport/watchdog.py','--label','terrortrain skybox build','--expect','300','--heartbeat','60','--stall','900','--max','3000','--log',W+'/log/build_sky.log','--','powershell','-NoProfile','-ExecutionPolicy','Bypass','-File','C:/source1/cs2port/build_maps.ps1','final','ttt_terrortrain ttt_terrortrain_3dskybox'],cwd='C:/source1/cs2port').returncode
sys.exit(main(sys.argv[1]))
